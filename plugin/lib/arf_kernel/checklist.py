"""Study obligations. The checklist shares the ledger's SQLite write lock, not its event sequence.

Each change appends versioned rows to a separate hash chain. Original requirements never disappear.
The canonical decision gates re-evaluate evidence, assignments and dependencies from disk.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
from collections import Counter
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import attachments, permissions, research, tasks
from .files import windows_name
from .kernel import Kernel, KernelError, State

Row = dict[str, Any]
LEAD = permissions.LEAD
OWNERS = (LEAD, *permissions.TEAMS)
VERIFIER = "evidence-verifier"
USER = "researcher"
CLOSED = {"verified", "waived"}
KEY = "checklist-v1"
ALERT = "The task register is unavailable or damaged. Restore the study backup before approving work."
SOURCE = attachments.DIRECTORY + "/"
MAX_BATCH = 10000


def _digest(data: Any) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()


def _read(k: Kernel) -> tuple[dict[str, Row], str]:
    db = k.store._db
    marker = db.execute("SELECT value FROM meta WHERE key=?", (KEY,)).fetchone()
    found = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='checklist_events'"
    ).fetchone()
    current = _digest([KEY, k.store.genesis])
    rows: dict[str, Row] = {}
    if not found and not marker:
        return rows, current
    if not found or not marker:
        raise KernelError(ALERT)
    for n, (seq, payload, tag) in enumerate(
        db.execute("SELECT seq,payload,tag FROM checklist_events ORDER BY seq"), 1
    ):
        if seq != n or _digest([current, n, payload]) != tag:
            raise KernelError(ALERT)
        current = tag
        changes = json.loads(payload)
        for row in changes:
            old = rows.get(row["id"])
            if row["revision"] != (old["revision"] + 1 if old else 1):
                raise KernelError(ALERT)
            rows[row["id"]] = row
    if marker[0] != current:
        raise KernelError(ALERT)
    return rows, current


def _append(k: Kernel, changes: list[Row], head: str) -> None:
    if not changes:
        return
    db = k.store._db
    if not db.in_transaction:
        raise KernelError("A checklist update needs a study transaction.")
    db.execute(
        "CREATE TABLE IF NOT EXISTS checklist_events (seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, tag TEXT NOT NULL)"
    )
    for operation in ("UPDATE", "DELETE"):
        db.execute(
            f"CREATE TRIGGER IF NOT EXISTS checklist_no_{operation} BEFORE {operation} ON checklist_events BEGIN SELECT RAISE(ABORT,'Checklist history is append-only'); END"
        )
    seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM checklist_events").fetchone()[0]
    payload = json.dumps(changes, sort_keys=True, ensure_ascii=True)
    tag = _digest([head, seq, payload])
    db.execute("INSERT INTO checklist_events VALUES (?,?,?)", (seq, payload, tag))
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (KEY, tag))
    k.store.checkpoint_due = True


def _text(text: Any, limit: int = 4000) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > limit or "\x00" in text:
        raise KernelError(f"Provide meaningful text of at most {limit} characters.")
    return text.strip()


def _event(row: Row, action: str, actor: str, note: str) -> None:
    row["revision"] += 1
    row["history"].append(
        {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "action": action,
            "by": actor,
            "note": note,
            "revision": row["revision"],
            "status": row["status"],
            "owner": row["owner"],
            "proof": row.get("proof", {}),
            "source_hash": row.get("source_hash", ""),
        }
    )


def _new(key: str, title: str, due: str, owner: str, depends: list[str], source: str, origin: str) -> Row:
    return {
        "id": key,
        "title": title,
        "due": due,
        "owner": owner,
        "depends": depends,
        "source": source,
        "origin": origin,
        "status": "pending",
        "revision": 0,
        "history": [],
    }


def _due(row: Row, s: State) -> int:
    if row["due"] == "decision":
        return min(int(row["step"]), len(s.stages))
    if row["due"] == "final":
        return len(s.stages)
    return min(int(row["due"]), len(s.stages))


def _path(k: Kernel, name: str, *, source: bool = False) -> Path:
    rel = Path(name)
    if (
        not name
        or rel.anchor
        or "\\" in name
        or ".." in rel.parts
        or rel.as_posix() != name
        or (os.name == "nt" and any(windows_name(part) != part for part in rel.parts))
    ):
        raise KernelError("Use a study-relative file path.")
    path = k.root.resolve() / rel
    if source:
        if not name.startswith(SOURCE):
            raise KernelError("Choose a study upload as the source.")
        attachments.resolve(k.root, name[len(SOURCE) :])
    elif name.casefold().startswith(SOURCE) or any(p.startswith(".") for p in rel.parts):
        raise KernelError("Supply a work product outside uploads and private folders.")
    if path.resolve() != path or not attachments.safe_file(path) or not path.stat().st_size:
        raise KernelError("Evidence or source is missing, empty or linked. Check the file.")
    return path


@lru_cache(maxsize=2048)
def _file_hash(path: Path, signature: tuple[int, ...]) -> str:
    return research.file_digest(path)


def _hash(k: Kernel, name: str, *, source: bool = False, fresh: bool = False) -> str:
    try:
        path = _path(k, name, source=source)
        st = path.stat()
        sig = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        result = research.file_digest(path) if fresh else _file_hash(path, sig)
        end = path.stat()
        if sig != (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns, end.st_ctime_ns):
            raise KernelError("The file changed during the check.")
        return result
    except (ValueError, RuntimeError, OSError) as exc:
        raise KernelError("The task file is unavailable. Check the path.") from exc


def _pdf(k: Kernel, name: str) -> int:
    reader = shutil.which("pdfinfo")
    if not reader:
        raise KernelError("Install pdfinfo (poppler-utils) to check declared PDF page coverage.")
    try:
        result = subprocess.run(
            [reader, str(_path(k, name, source=True))],
            env={**os.environ, "LC_ALL": "C"},
            capture_output=True,
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise KernelError("Cannot inspect PDF page count. Record partial or blocked work.") from exc
    match = re.search(rb"^Pages:\s+(\d+)\s*$", result.stdout, re.M)
    count = int(match[1]) if match and not result.returncode else 0
    if not count:
        raise KernelError("Cannot confirm PDF page count. Record partial or blocked work.")
    return count


def _team(k: Kernel, s: State, recorded: set[str]) -> dict[str, Row]:
    """Read team plans without calling pending_stage or gate_is_current recursively."""
    rows: dict[str, Row] = {}
    for key, plan, progress in tasks.obligations(k, s, recorded):
        row = _new(key, plan["objective"], str(plan["stage"] + 1), plan["owner"], [], "", "team")
        state = progress["status"]
        issue = ""
        if plan["brief"] != s.confirmed_version or any(
            s.gates.get(i) != g for i, g in enumerate(plan["gates"])
        ):
            issue = "Assignment prerequisites changed."
        for kind, record in plan["inputs"].items():
            if kind not in s.artifacts or tasks._reference(s.artifacts[kind]) != record:
                issue = "The assignment inputs changed."
        if any(s.jobs.get(j, {}).get("state") in ("reserved", "dispatched") for j in progress["runs"]):
            issue = "An associated run is still outstanding."
        row.update(
            status={"ready": "pending", "produced": "submitted"}.get(state, state),
            checks=[step for check in plan["checks"] for step in _split(check)],
            team_stamp=_digest([plan, progress]),
            team_issue=issue,
            proof={
                "files": progress["files"],
                "inputs": {v["path"]: v["sha256"] for v in plan["inputs"].values()},
                "note": progress["history"][-1]["note"],
            },
            team_history=progress["history"],
        )
        rows[key] = row
    return rows


def _evaluate(k: Kernel, s: State, rows: dict[str, Row], *, fresh: bool = False) -> dict[str, Row]:
    teams = _team(k, s, set(rows))
    # W identifiers are generated by the existing team task store. Only review history is mirrored.
    for key, team in teams.items():
        saved = rows.get(key)
        if saved:
            team.update(revision=saved["revision"], history=saved["history"])
            if (
                saved.get("basis")
                and team["team_stamp"] == saved.get("team_stamp")
                and saved["status"] == "verified"
            ):
                team["basis"] = saved["basis"]
            if saved["status"] == "waived" or team["team_stamp"] == saved.get("team_stamp"):
                team["status"] = saved["status"]
        rows[key] = team
    for key in rows:
        if key.startswith("W") and key not in teams:
            raise KernelError(ALERT)
    results: dict[str, Row] = {}
    cache: dict[tuple[str, bool], str] = {}

    def present(name: str, source: bool = False) -> str:
        if (name, source) not in cache:
            cache[name, source] = _hash(k, name, source=source, fresh=fresh)
        return cache[name, source]

    from graphlib import TopologicalSorter

    graph: dict[str, list[str]] = {key: list(row["depends"]) for key, row in rows.items()}
    for key, row in rows.items():
        if row.get("parent"):
            graph[row["parent"]].append(key)
    for key in TopologicalSorter(graph).static_order():
        row = rows[key]
        prerequisites = graph[key]
        issue = ""
        status = row["status"]
        proof = row.get("proof", {})
        deps = {ident: results[ident]["stamp"] for ident in prerequisites}
        if status != "waived":
            if any(results[ident]["status"] not in CLOSED for ident in deps):
                issue = "Finish prerequisite tasks first."
            elif row.get("team_issue"):
                issue = row["team_issue"]
            elif "basis" in row and deps != row["basis"]:
                issue = "A prerequisite changed. Review the work again."
            try:
                if row.get("source_hash") and present(row["source"], True) != row["source_hash"]:
                    issue = "Source changed. Review it again."
                if status in ("submitted", "verified"):
                    if not proof.get("files"):
                        issue = "No output evidence was submitted."
                    for name, digest in {**proof.get("inputs", {}), **proof.get("files", {})}.items():
                        if present(name) != digest:
                            issue = "Evidence or input changed. Recheck the work."
            except KernelError as exc:
                issue = str(exc)
        actual = (
            ("stale" if status in ("running", "partial", "verified", "submitted") else "blocked")
            if issue
            else status
        )
        child_ids = [child for child in prerequisites if child not in row["depends"]]
        results[key] = {
            **row,
            "children": child_ids,
            "status": actual,
            "recorded": status,
            "issue": issue,
            "step": _due(row, s),
            "stamp": _digest([row, issue, actual, deps]),
        }
    return dict(sorted(results.items(), key=lambda pair: (pair[0][0], int(pair[0][1:]))))


def board(k: Kernel, s: State | None = None, *, fresh: bool = False) -> Row:
    try:
        with k.store.transaction():
            s = s or k.state()
            saved, head = _read(k)
            rows = _evaluate(k, s, saved, fresh=fresh)
            counts = Counter(r["status"] for r in rows.values())
            total = len(rows)
            sources = [r for r in rows.values() if r["source"]]
            problems = [
                r for r in rows.values() if r["status"] in ("stale", "partial", "returned", "blocked")
            ]
            problems.sort(key=lambda r: (r["due"] != "decision", bool(r["children"]), r["step"]))
            summary = {
                "total": total,
                "verified": counts["verified"],
                "waived": counts["waived"],
                "open": total - counts["verified"] - counts["waived"],
                "counts": dict(counts),
                "urgent": sum(r["due"] == "decision" and r["status"] not in CLOSED for r in rows.values()),
                "attention": [f"{r['id']} {r['owner']} {r['status']}" for r in problems[:5]],
                "more_attention": max(0, len(problems) - 5),
                "files": len(sources),
                "files_verified": sum(r["status"] == "verified" for r in sources),
                "files_waived": sum(r["status"] == "waived" for r in sources),
            }
            return {
                "summary": summary,
                "items": list(rows.values()),
                "head": head,
                "stamp": _digest([head, [r["stamp"] for r in rows.values()]]),
            }
    except (sqlite3.Error, ValueError, TypeError, KeyError, OSError, IndexError, RecursionError) as exc:
        raise KernelError(ALERT) from exc


def summary(k: Kernel, s: State) -> Row:
    try:
        return dict(board(k, s)["summary"])
    except KernelError:
        return {"error": ALERT, "total": 0, "open": 1}


def describe(counts: Row) -> str:
    if counts.get("error"):
        return ALERT
    if not counts["total"]:
        return "No registered requirements."
    text = f"{counts['verified']}/{counts['total']} tasks verified · {counts['open']} open · {counts['waived']} waived"
    if counts.get("urgent"):
        text += f" · {counts['urgent']} before decision"
    if counts.get("attention"):
        text += " · Check " + ", ".join(counts["attention"])
        if counts.get("more_attention"):
            text += f" and {counts['more_attention']} more in Tasks"
    if counts["files"]:
        text += f" · {counts['files_verified']}/{counts['files']} file reviews verified"
    return text


def blockers(k: Kernel, s: State, stage: int | None = None, *, fresh: bool = False) -> list[str]:
    try:
        rows = board(k, s, fresh=fresh)["items"]
    except KernelError:
        return [ALERT]
    outstanding = [
        r["id"]
        for r in rows
        if r["status"] not in CLOSED and (r["due"] == "decision" if stage is None else r["step"] <= stage + 1)
    ]
    if not outstanding:
        return []
    return [
        f"{len(outstanding)} required tasks still open. See Tasks or arf todo list. "
        + ", ".join(outstanding[:12])
    ]


def decision(k: Kernel, s: State) -> None:
    reasons = blockers(k, s, fresh=True)
    if reasons:
        raise KernelError(reasons[0])


def _split(text: str) -> list[str]:
    # Preserve prose as a whole when no explicit boundaries exist. Never truncate long instructions.
    parts = re.split(r"(?:\r?\n+|;\s+|(?<!\S)(?=\d{1,4}[.)]\s+))", text)
    titles = []
    for part in parts:
        clean = re.sub(r"^\s*(?:[-+*•]\s+|\d{1,4}[.)]\s+)?(?:\[[ xX]\]\s+)?", "", part).strip()
        if clean:
            titles.append(clean)
    return titles or [_text(text, 20000)]


def _selected(k: Kernel, names: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for name in names:
        path = attachments.resolve(k.root, name)
        if name.endswith("/"):
            found = False
            for child, _ in attachments.scan(k.root, path, recursive=True):
                if not child.endswith("/"):
                    seen[SOURCE + child] = None
                    found = True
            if not found:
                raise KernelError("This selected folder contains no eligible files.")
        else:
            seen[SOURCE + name] = None
    return list(seen)


def add(
    k: Kernel,
    actor: str,
    text: str,
    *,
    due: str = "final",
    owner: str = LEAD,
    depends: list[str] | None = None,
    names: list[str] | None = None,
    origin: str = "manual",
    expected: str | None = None,
    parent: str = "",
) -> list[str]:
    if actor not in (USER, LEAD, *permissions.TEAMS) or owner not in (LEAD, *permissions.TEAMS):
        raise KernelError("Only the researcher or lead assigns work to a producing role.")
    with k.store.transaction():
        s = k.state()
        k._agent_may_act(s)
        current = board(k, s)
        if expected is not None and expected != current["stamp"]:
            raise KernelError("The task list changed. Refresh it before adding work.")
        if due not in {"final", "decision", *(str(i + 1) for i in range(len(s.stages)))}:
            raise KernelError("Choose a valid step, decision or final deadline.")
        by_id = {row["id"]: row for row in current["items"]}
        deps = list(dict.fromkeys(depends or []))
        if any(name not in by_id for name in deps):
            raise KernelError("Choose existing task IDs as prerequisites.")
        if actor not in (USER, LEAD) and (
            not parent or actor != owner or by_id.get(parent, {}).get("owner") != actor
        ):
            raise KernelError("Add critical steps only to your own assignment.")
        if parent:
            if parent not in by_id or by_id[parent]["recorded"] in CLOSED or deps:
                raise KernelError("Choose an open parent without additional dependency edges.")
            due = "decision" if due == "decision" else by_id[parent]["due"]
        sources = _selected(k, names or [])
        titles = [] if sources and text == "I added files for you." else _split(_text(text, 20000))
        if len(titles) + len(sources) > MAX_BATCH:
            raise KernelError("Too many tasks for one request. Divide it into groups of at most 10,000.")
        next_id = 1 + sum(key.startswith("T") for key in by_id)
        changes: list[Row] = []
        for title, source in [
            *((title, "") for title in titles),
            *(("Review " + name[len(SOURCE) :], name) for name in sources),
        ]:
            row = _new(f"T{next_id + len(changes)}", title, due, owner, deps, source, origin)
            row["parent"] = parent
            if due == "decision":
                row["step"] = min(by_id[parent]["step"] if parent else len(s.stages), s.stage + 1)
            _event(row, "add", actor, "")
            changes.append(row)
        _append(k, changes, current["head"])
        return [row["id"] for row in changes]


class Request(str):
    """Carry trusted UI metadata separately from filenames, prompt text and model responses."""

    text: str
    names: list[str]
    policy: str
    mode: str
    selection: str

    def __new__(
        cls, shown: str, text: str, names: list[str], policy: str, mode: str, selection: str = ""
    ) -> Request:
        obj = super().__new__(cls, shown)
        obj.text = text
        obj.names = names
        obj.policy = policy
        obj.mode = mode
        obj.selection = selection
        return obj


def inferred_deadline(text: str) -> str:
    return (
        "decision"
        if re.search(
            r"(?i)\bbefore (?:you |we )?(?:(?:taking|making|take|make) )?(?:any |the |a |next )?(?:decision|approv\w*|confirm\w*|deciding|proceeding|starting a run)\b",
            text,
        )
        else "final"
    )


def capture(k: Kernel, request: Request, mode: str) -> None:
    if request.mode != mode:
        raise KernelError("The access mode changed. Review the request again.")
    text = request.text
    if request.policy == "discussion":
        return
    # Preserve short interview answers and questions. Explicit lists and uploads always create rows.
    instruction = re.match(
        r"(?i)^\s*(?:[-*•]\s|\d+[.)]\s|(?:(?:can|could|would|will) you |please |we (?:need|have) to |i (?:want|need) you to )?(?:review|check|compare|create|build|design|implement|verify|analy[sz]e|test|prepare|fix|write|run|audit|read|summari[sz]e|update|add|research|find|draft|investigate|complete|evaluate|extract|revise|report|translate|calculate|make|finish|develop|organize|list|assess|validate|include|ensure|do)\b)",
        text,
    )
    discussion = re.match(
        r"(?i)^(?:an? |explain |what |where |how |why |when |tell me |can you explain|is there )", text
    )
    due = inferred_deadline(text) if request.policy == "auto" else request.policy
    if request.policy == "auto" and not request.names and due == "final":
        if text in ("Go on with the next step.", "I added files for you."):
            return
        if len(_split(text)) == 1:
            if (
                text.startswith("-")
                and not re.match(r"^-\s+\[[ xX]\]", text)
                and not re.match(
                    r"^-\s+(?:check|review|verify|test|write|read|add|run|compare)\b", text, re.I
                )
            ):
                return
            if (
                re.match(r"(?i)^(?:summari[sz]e|explain|recap)\b", text)
                and k.pending_stage(k.state()) is None
            ):
                return
            if not instruction and (
                mode == "chat"
                or text.endswith("?")
                or discussion
                or re.fullmatch(r"(?i)(?:hello|hi|thanks|ok|continue|start|go on)[.! ]*", text)
            ):
                return
    add(k, USER, text, names=request.names, due=due, origin="message")


def _row(view: Row, key: str) -> Row:
    for row in view["items"]:
        if row["id"] == key:
            return dict(row)
    raise KernelError("Unknown task. Check arf todo list.")


def _pdf_pages(k: Kernel, row: Row, actor: str, start: int, end: int) -> str:
    source = row["source"]
    if not source.lower().endswith(".pdf") or not row.get("source_hash"):
        raise KernelError("Start the PDF task before reading page ranges.")
    if not 1 <= start <= end <= start + 4:
        raise KernelError("Read at most five consecutive pages at a time.")
    reader = shutil.which("pdftotext")
    if not reader:
        raise KernelError("Install pdftotext or mark the task blocked.")
    try:
        done = subprocess.run(
            [
                reader,
                "-f",
                str(start),
                "-l",
                str(end),
                "-enc",
                "UTF-8",
                str(_path(k, source, source=True)),
                "-",
            ],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise KernelError("Unable to extract those pages.") from exc
    raw = done.stdout.decode("utf-8", errors="replace")
    pages = raw.rstrip("\n").removesuffix("\f").split("\f")
    if done.returncode or len(pages) != end - start + 1 or any(not p.strip() for p in pages):
        raise KernelError(
            "Missing or unreadable page text. Check the range or record partial work and arrange OCR."
        )
    if len(raw) > 18000:
        raise KernelError("Too much text. Read a smaller range or record a partial review.")
    if _hash(k, source, source=True, fresh=True) != row["source_hash"]:
        raise KernelError("The source changed during extraction. Restart the task.")
    seen = row.setdefault("pages", {}).setdefault(actor, [])
    row["pages"][actor] = sorted(set(seen) | set(range(start, end + 1)))
    return "\n".join(f"Page {i}\n{page}" for i, page in enumerate(pages, start))


def _coverage(k: Kernel, row: Row, actor: str) -> None:
    if row["source"].lower().endswith(".pdf"):
        number = _pdf(k, row["source"])
        if row.get("pages", {}).get(actor, []) != list(range(1, number + 1)):
            raise KernelError(
                f"{actor} must inspect all {number} pages through arf todo read. Record partial work until then."
            )


def act(
    k: Kernel,
    actor: str,
    key: str,
    action: str,
    stamp: str,
    *,
    note: str = "",
    output: str = "",
    location: str = "",
    owner: str = "",
    start: int = 0,
    end: int = 0,
    researcher: bool = False,
    checks: list[str] | None = None,
) -> Row:
    if actor == USER and not researcher:
        raise KernelError("Researcher actions require the signed-in study page.")
    if actor != USER and (issue := permissions.command_issue(actor, "todo", action)):
        raise KernelError(issue)
    with k.store.transaction():
        s = k.state()
        k._agent_may_act(s)
        view = board(k, s, fresh=True)
        row = _row(view, key)
        if not stamp or row["stamp"] != stamp:
            raise KernelError("Task or evidence changed. Inspect the latest task and try again.")
        before = row["status"]
        recorded = row["recorded"]
        team = key.startswith("W")
        ready = {r["id"]: r["stamp"] for r in view["items"] if r["status"] in CLOSED}
        owner_action = actor == row["owner"]
        required = row["depends"] + row["children"]
        reviewer = "adjudicator" if row["owner"] == VERIFIER else VERIFIER
        if action not in ("start", "read"):
            note = _text(note)
        if checks and (not team or action != "verify"):
            raise KernelError("Use --check findings only when verifying W assignments.")
        if action == "waive" and actor == USER:
            if before in CLOSED:
                raise KernelError("Only unresolved work can be waived.")
            row["status"] = "waived"
        elif action == "reopen" and actor == USER:
            if team and row.get("proof", {}).get("files"):
                row["status"] = "submitted"
            elif team:
                row["status"] = {"ready": "pending"}.get(row["team_history"][-1]["action"], "pending")
            else:
                row["status"] = "pending"
                for attr in ("basis", "source_hash", "pages", "proof"):
                    row.pop(attr, None)
        elif action == "assign" and actor in (USER, LEAD) and not team and before not in CLOSED:
            if owner not in (LEAD, *permissions.TEAMS) or before == "submitted":
                raise KernelError("Choose a producing team for unsubmitted work.")
            row.update(owner=owner, status="pending")
            for attr in ("basis", "source_hash", "pages", "proof"):
                row.pop(attr, None)
        elif (
            action == "start"
            and owner_action
            and not team
            and before in ("pending", "blocked", "partial", "returned", "stale", "running")
        ):
            if any(dep not in ready for dep in required):
                raise KernelError("Verify prerequisites before starting this task.")
            if before not in ("partial", "running") or row.get("issue"):
                row.pop("pages", None)
            row.update(status="running", basis={dep: ready[dep] for dep in required})
            row.pop("proof", None)
            if row["source"]:
                row["source_hash"] = _hash(k, row["source"], source=True, fresh=True)
        elif (
            action in ("partial", "block")
            and owner_action
            and not team
            and before not in (*CLOSED, "submitted")
        ):
            if action == "partial" and before not in ("running", "partial"):
                raise KernelError("Start the task before declaring partial progress.")
            row["status"] = "partial" if action == "partial" else "blocked"
        elif (
            action == "read"
            and not team
            and (
                (owner_action and before in ("running", "partial"))
                or (actor == reviewer and before == "submitted")
            )
        ):
            content = _pdf_pages(k, row, actor, start, end or start)
            note = f"Extracted pages {start}-{end or start}"
        elif action == "submit" and owner_action and not team and before in ("running", "partial"):
            _coverage(k, row, actor)
            file = _text(output, 1024)
            sha = _hash(k, file, fresh=True)
            if sha == row.get("source_hash"):
                raise KernelError("Submit the work product, not a copy of the source.")
            location = _text(location, 500)
            if row["source"]:
                for other in view["items"]:
                    if (
                        not other["source"]
                        or other["source"] == row["source"]
                        or other["status"] not in ("submitted", "verified")
                    ):
                        continue
                    proof = other["proof"]
                    if sha in proof["files"].values() and " ".join(
                        proof["location"].casefold().split()
                    ) == " ".join(location.casefold().split()):
                        raise KernelError(
                            f"Give this source its own evidence location. The same passage is used by {other['id']}."
                        )
            row.update(
                status="submitted",
                proof={"files": {file: sha}, "note": note, "location": location},
            )
        elif action in ("verify", "return") and actor == reviewer and before == "submitted":
            if action == "verify":
                if team:
                    findings = [_text(item, 1000) for item in (checks or [note])]
                    if len(findings) != len(row["checks"]) or len({f.casefold() for f in findings}) != len(
                        findings
                    ):
                        raise KernelError(
                            "Include one distinct --check finding for each team check in todo show order."
                        )
                    if any(f.casefold() == row["proof"]["note"].casefold() for f in findings):
                        raise KernelError("A team check needs an independent finding.")
                    row["basis"] = {dep: ready[dep] for dep in required}
                    if checks:
                        note += "".join(f"\nCheck {i}. {finding}" for i, finding in enumerate(findings, 1))
                _coverage(k, row, actor)
                if row["proof"].get("note", "").casefold() == note.casefold():
                    raise KernelError(
                        "Record an independent finding rather than repeating the delivery note."
                    )
            row["status"] = "verified" if action == "verify" else "returned"
        else:
            raise KernelError(
                f"{actor} cannot {action} {key} while it is {before}. Check the owner and current state."
            )
        if action == "block" and recorded == "verified":
            row.pop("proof", None)
        for attr in ("recorded", "stamp", "issue", "children"):
            row.pop(attr, None)
        if row["due"] != "decision":
            row.pop("step", None)
        _event(row, action, actor, note)
        _append(k, [row], view["head"])
        result = _row(board(k, s), key)
        if action == "read":
            return {"id": key, "stamp": result["stamp"], "text": content}
        if action in ("verify", "submit") and result["status"] != row["status"]:
            raise KernelError("The evidence changed during review. Recheck it.")
        return result


def local_summary(view: Row, actor: str) -> str:
    def line(r: Row) -> str:
        return f"{r['id']} {r['status']}" + (f" under {r['parent']}" if r.get("parent") else "")

    mine = [r for r in view["items"] if r["owner"] == actor and r["status"] not in CLOSED]
    mine.sort(key=lambda r: (r["due"] != "decision", r["step"]))
    names = ", ".join(line(r) for r in mine[:20])
    if len(mine) > 20:
        names += f" and {len(mine) - 20} more. Page through arf todo list --mine."
    return f"Study · {describe(view['summary'])}. {actor} · {len(mine)} open. " + names


def delegate(k: Kernel, role: str, order: str) -> list[str]:
    """Persist before dispatch, including reviewer work. A targeted review continues an existing task."""
    if role not in permissions.TEAMS:
        raise KernelError("Delegate to a named ARF role.")
    order = _text(order, 20000)
    with k.store.transaction():
        state = k.state()
        k._agent_may_act(state)
        view = board(k, state)
        match = re.fullmatch(r"(Verify|Work) ([TW]\d+(?:[ ,]+[TW]\d+)*)", order, re.I)
        if match:
            ids = re.findall(r"[TW]\d+", match[2].upper())
            for key in ids:
                row = _row(view, key)
                if match[1].lower() == "verify":
                    authorized = "adjudicator" if row["owner"] == VERIFIER else VERIFIER
                    if role != authorized or row["status"] != "submitted":
                        raise KernelError("Assign the required independent verifier a submitted task.")
                elif row["owner"] != role or row["status"] in CLOSED:
                    raise KernelError("Assign only open tasks owned by that team.")
            return ids
        link = re.fullmatch(r"Parent ([TW]\d+)\s*\n(.+)", order, re.S)
        candidates = [
            r["id"]
            for r in view["items"]
            if r["owner"] == LEAD and r["status"] not in (*CLOSED, "submitted") and not r.get("parent")
        ]
        parent = link[1] if link else candidates[0] if len(candidates) == 1 else ""
        body = link[2] if link else order
        return add(
            k,
            LEAD,
            body,
            owner=role,
            due="decision" if re.search(r"(?im)^\s*critical\s*:", body) else inferred_deadline(body),
            origin="delegation",
            parent=parent,
        )


def delegation_status(view: Row, role: str, ids: list[str]) -> str:
    states = [f"{r['id']} {r['status']}" for r in view["items"] if r["id"] in ids]
    return (
        local_summary(view, role)
        + " Assigned · "
        + ", ".join(states[:30])
        + ". A reply alone never completes work."
    )


def parser(sub: Any) -> None:
    todo = sub.add_parser("todo", help="Inspect or update the study checklist").add_subparsers(
        dest="sub", required=True
    )
    listing = todo.add_parser("list")
    listing.add_argument("--mine", action="store_true")
    listing.add_argument("--offset", type=int, default=0)
    todo.add_parser("show").add_argument("id")
    create = todo.add_parser("add")
    create.add_argument("title")
    create.add_argument("--owner", default=LEAD)
    create.add_argument("--due", default="final")
    create.add_argument("--depends", action="append", default=[])
    child = todo.add_parser("child")
    child.add_argument("parent")
    child.add_argument("title")
    child.add_argument("--critical", action="store_true")
    for action in ("start", "block", "partial", "submit", "read", "verify", "return", "assign"):
        command = todo.add_parser(action)
        command.add_argument("id")
        command.add_argument("--stamp", required=True)
        if action not in ("start", "read"):
            command.add_argument("--note", required=True)
        if action == "verify":
            command.add_argument(
                "--check", action="append", help="One finding per W check, in the listed order."
            )
        if action == "read":
            command.add_argument("--page", type=int, required=True)
            command.add_argument("--end", type=int, default=0)
        if action == "submit":
            command.add_argument("--output", required=True)
            command.add_argument("--location", required=True)
        if action == "assign":
            command.add_argument("--owner", required=True)


def command(k: Kernel, a: argparse.Namespace) -> str:
    actor = a.actor
    data: Any
    if a.sub == "add":
        data = add(k, actor, a.title, owner=a.owner, due=a.due, depends=a.depends)
    elif a.sub == "child":
        data = add(
            k,
            actor,
            a.title,
            parent=a.parent,
            owner=actor,
            due="decision" if a.critical else "final",
            origin="subtask",
        )
    elif a.sub in ("list", "show"):
        view = board(k)
        if a.sub == "show":
            data = _row(view, a.id)
        else:
            rows = [r for r in view["items"] if not a.mine or r["owner"] == actor]
            fields = (
                "id",
                "title",
                "owner",
                "due",
                "step",
                "parent",
                "children",
                "depends",
                "status",
                "issue",
                "stamp",
            )
            data = {
                "study": view["summary"],
                "local": local_summary(view, actor),
                "matched": len(rows),
                "items": [
                    {field: str(row[field])[:180] if field == "title" else row.get(field) for field in fields}
                    for row in rows[max(0, a.offset) : max(0, a.offset) + 30]
                ],
            }
    else:
        data = act(
            k,
            actor,
            a.id,
            a.sub,
            a.stamp,
            note=getattr(a, "note", ""),
            owner=getattr(a, "owner", ""),
            checks=getattr(a, "check", None),
            output=getattr(a, "output", ""),
            location=getattr(a, "location", ""),
            start=getattr(a, "page", 0),
            end=getattr(a, "end", 0),
        )
    return json.dumps(data, ensure_ascii=False)
