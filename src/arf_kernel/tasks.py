"""Recoverable team assignments. The study ledger still owns all research decisions."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import Any

from . import permissions, research
from .claims import FormatError
from .kernel import RECORD_DIR, Kernel, KernelError, State

LEAD = permissions.LEAD
OWNERS = (LEAD, *permissions.PRODUCERS)
TRANSITIONS = {
    "checkpoint": ("running",),
    "block": ("ready", "running", "blocked"),
    "finish": ("running", "blocked"),
    "retry": ("running", "blocked", "produced"),
}


@contextmanager
def _database(kernel: Kernel, *, write: bool = False) -> Iterator[sqlite3.Connection]:
    path = kernel.root.resolve() / RECORD_DIR / "team-tasks.db"
    try:
        if path.resolve() != path or (path.exists() and path.stat().st_nlink != 1):
            raise KernelError("The team task record must be a local file in this study's record folder.")
        name = str(path) if write else path.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(name, uri=not write, isolation_level=None, timeout=5)) as db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if write and version == 0:
                db.execute(
                    "CREATE TABLE task (id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, "
                    "plan TEXT NOT NULL, progress TEXT NOT NULL)"
                )
                db.execute("PRAGMA user_version = 1")
                version = 1
            if version != 1:
                raise KernelError("This team task record uses an unsupported format.")
            yield db
            if write:
                db.commit()
                kernel.store.checkpoint_due = True
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError) as exc:
        raise KernelError(
            "The team task record could not be read or saved. Check the study's storage."
        ) from exc


def _note(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        raise KernelError("Describe the objective or checkpoint in plain language.")
    return text


def _output(root: Path, name: str) -> str:
    relative = Path(name)
    windows = PureWindowsPath(name)
    if (
        not relative.parts
        or relative.anchor
        or windows.anchor
        or ".." in windows.parts
        or ".." in relative.parts
    ):
        raise KernelError("Name an output file relative to the study folder.")
    try:
        resolved = (root / relative).resolve().relative_to(root.resolve())
    except (ValueError, OSError, RuntimeError) as exc:
        raise KernelError("Name an output file inside the study folder.") from exc
    forbidden = {RECORD_DIR.casefold(), "researcher-files"}
    if not resolved.parts or forbidden.intersection(
        part.casefold() for part in (*relative.parts, *resolved.parts)
    ):
        raise KernelError("Choose an output outside the study record and the researcher's uploaded files.")
    return resolved.as_posix()


def _reference(entry: dict[str, Any]) -> dict[str, Any]:
    return {field: entry[field] for field in ("path", "sha256", "version")}


def _unchanged(root: Path, refs: dict[str, str]) -> bool:
    return not research.changed_inputs(root, refs)


def _active(kernel: Kernel, state: State) -> int:
    if state.closed or state.paused:
        raise KernelError("Team tasks are on hold while the study is paused or closed.")
    from . import checklist

    checklist.board(kernel, state)
    stage = kernel.pending_stage(state)
    if not state.brief_confirmed or stage is None or stage == 0:
        raise KernelError("Start a team task after the plan is approved and while a study stage is open.")
    return stage


def _issue(kernel: Kernel, state: State, plan: dict[str, Any], *, check_files: bool = False) -> str:
    if not state.brief_confirmed or state.confirmed_version != plan["brief"]:
        return "The approved study plan changed."
    for stage, digest in enumerate(plan["gates"]):
        if state.gates.get(stage) != digest or not kernel.gate_is_current(state, stage):
            return "An earlier stage changed or needs review again."
    for kind, source in plan["inputs"].items():
        current = state.artifacts.get(kind)
        if current is None or _reference(current) != source:
            return f"The registered {kind} changed."
        if check_files and not _unchanged(kernel.root, {source["path"]: source["sha256"]}):
            return f"The saved {kind} file changed or is unavailable."
    if check_files:
        # Tickets may omit a prerequisite. Check the approved stages only so
        # teams can still edit the deliverable currently being prepared.
        return _prerequisite_issue(kernel, state, plan["stage"])
    return ""


def _prerequisite_issue(kernel: Kernel, state: State, stage: int) -> str:
    changed = kernel._artifact_changes(state, stage - 1)
    return changed[0] if changed else ""


def _save_event(progress: dict[str, Any], actor: str, action: str, note: str = "") -> None:
    progress["history"].append(
        {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "by": actor,
            "attempt": progress["attempt"],
            "action": action,
            "note": note,
        }
    )


def create(
    kernel: Kernel,
    actor: str,
    owner: str,
    objective: str,
    inputs: list[str],
    outputs: list[str],
    checks: list[str],
) -> str:
    if actor != LEAD or owner not in OWNERS:
        raise KernelError("The Research Lead assigns team tasks to a producing team.")
    if not outputs or not checks:
        raise KernelError("Name the output files and how the team will check them.")
    # The existing ledger lock keeps authorization and registered input versions stable
    # through the sidecar transaction. No event or approval is written to the ledger.
    with kernel.store.transaction():
        state = kernel.state()
        stage = _active(kernel, state)
        refs = {}
        for kind in sorted(set(inputs)):
            entry = state.artifacts.get(kind)
            if entry is None or entry["stage"] > stage:
                raise KernelError(
                    f"Choose a registered input available at this stage. '{kind}' is unavailable."
                )
            refs[kind] = _reference(entry)
        plan = {
            "brief": state.confirmed_version,
            "stage": stage,
            "gates": [state.gates[number] for number in range(stage)],
            "owner": owner,
            "objective": _note(objective),
            "inputs": refs,
            "outputs": sorted({_output(kernel.root, path) for path in outputs}),
            "checks": sorted({_note(check) for check in checks}),
        }
        if issue := _issue(kernel, state, plan, check_files=True):
            raise KernelError(issue)
        progress: dict[str, Any] = {
            "status": "ready",
            "tracked": True,
            "attempt": 0,
            "runs": [],
            "tickets": [],
            "files": {},
            "history": [],
        }
        _save_event(progress, actor, "assigned")
        key = research.digest(plan)
        with _database(kernel, write=True) as db:
            db.execute(
                "INSERT OR IGNORE INTO task (key, plan, progress) VALUES (?, ?, ?)",
                (key, json.dumps(plan), json.dumps(progress)),
            )
            number = db.execute("SELECT id FROM task WHERE key = ?", (key,)).fetchone()[0]
            from .memory import local

            marker = local(kernel, "team-register")
            marker.parent.mkdir(exist_ok=True)
            marker.touch(exist_ok=True)
            return f"W{number}"


def _find(db: sqlite3.Connection, name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    row = db.execute("SELECT plan, progress FROM task WHERE 'W' || id = ?", (name,)).fetchone()
    if row is None:
        raise KernelError(f"No team task named {name}. See arf task list.")
    return json.loads(row[0]), json.loads(row[1])


def _produced(kernel: Kernel, plan: dict[str, Any]) -> dict[str, str]:
    files = {}
    for name in plan["outputs"]:
        if _output(kernel.root, name) != name:
            raise KernelError(f"The planned output moved: {name}.")
        try:
            files[name] = research.file_digest(research.local_path(kernel.root, name))
        except (OSError, FormatError) as exc:
            raise KernelError(f"The planned output is missing or unreadable: {name}.") from exc
    return files


def update(
    kernel: Kernel,
    actor: str,
    name: str,
    action: str,
    *,
    attempt: int | None = None,
    note: str = "",
    runs: list[str] | None = None,
    tickets: list[str] | None = None,
) -> dict[str, Any]:
    with kernel.store.transaction():
        state = kernel.state()
        stage = _active(kernel, state)
        path = kernel.root / RECORD_DIR / "team-tasks.db"
        if not path.is_file():
            raise KernelError("This study has no team tasks. The Research Lead assigns them.")
        with _database(kernel, write=True) as db:
            plan, progress = _find(db, name)
            if issue := _issue(kernel, state, plan, check_files=True):
                raise KernelError(issue + " Use the current inputs for a new assignment.")
            if plan["stage"] != stage:
                raise KernelError("This assignment is for a different stage. Read the current study status.")
            allowed = LEAD if action == "retry" else plan["owner"]
            if actor != allowed and (actor, action) != (LEAD, "block"):
                raise KernelError(f"{allowed} handles this step of {name}.")
            before = progress["status"]
            if action == "start":
                if before != "ready":
                    raise KernelError(
                        f"{name} is already {before}. Read it with arf task show {name} before doing more work."
                    )
                progress["attempt"] += 1
                progress["status"] = "running"
            else:
                if attempt != progress["attempt"]:
                    raise KernelError(f"The attempt number for {name} changed. Read the current task.")
                if action == "finish" and before == "produced":
                    if _produced(kernel, plan) != progress["files"]:
                        raise KernelError(
                            "A delivered file changed. Hand in a new assignment with its current inputs."
                        )
                    return _present(kernel, state, name, plan, progress, files=False)
                if before not in TRANSITIONS[action] or (action == "finish" and attempt == 0):
                    raise KernelError(f"{name} is {before}. Check the current task before making progress.")
                note = _note(note)
                if action == "retry":
                    if before == "produced":
                        from . import checklist

                        detail = checklist._row(checklist.board(kernel, state), name)
                        if detail["status"] not in ("stale", "returned"):
                            raise KernelError("Retry delivered work only after a return or evidence change.")
                        progress["files"] = {}
                    pending = [
                        job
                        for job in progress["runs"]
                        if state.jobs[job]["state"] in ("reserved", "dispatched")
                    ]
                    if pending:
                        raise KernelError("Wait for or resolve the existing run first: " + ", ".join(pending))
                    progress["status"] = "ready"
                elif action == "finish":
                    from . import checklist

                    items = checklist.board(kernel, state)["items"]
                    if any(
                        child.get("parent") == name and child["status"] not in checklist.CLOSED
                        for child in items
                    ):
                        raise KernelError(
                            "Finish the required child tasks before delivering this assignment."
                        )
                    progress["files"] = _produced(kernel, plan)
                    progress["status"] = "produced"
                else:
                    for values, known, field in (
                        (runs, state.jobs, "runs"),
                        (tickets, state.tickets, "tickets"),
                    ):
                        for value in values or ():
                            if value not in known:
                                raise KernelError(f"{value} is not in the current study record.")
                        progress[field] = list(dict.fromkeys([*progress[field], *(values or ())]))
                    if action == "block":
                        progress["status"] = "blocked"
            _save_event(progress, actor, action, note)
            db.execute("UPDATE task SET progress = ? WHERE 'W' || id = ?", (json.dumps(progress), name))
            return _present(kernel, state, name, plan, progress, files=False)


def _present(
    kernel: Kernel,
    state: State,
    name: str,
    plan: dict[str, Any],
    progress: dict[str, Any],
    *,
    files: bool = True,
) -> dict[str, Any]:
    issue = _issue(kernel, state, plan, check_files=files)
    if not issue and progress["status"] != "produced" and kernel.pending_stage(state) != plan["stage"]:
        issue = "The study is now at a different stage."
    if not issue and files and not _unchanged(kernel.root, progress["files"]):
        issue = "A delivered file changed or is unavailable."
    return {"id": name, **plan, **progress, "current": not issue, "issue": issue}


def show(kernel: Kernel, state: State, name: str) -> dict[str, Any]:
    if not (kernel.root / RECORD_DIR / "team-tasks.db").is_file():
        raise KernelError("This study has no team tasks yet.")
    with _database(kernel) as db:
        plan, progress = _find(db, name)
        return _present(kernel, state, name, plan, progress)


def listing(kernel: Kernel, state: State) -> list[dict[str, Any]]:
    if not (kernel.root / RECORD_DIR / "team-tasks.db").is_file():
        return []
    with _database(kernel) as db:
        tasks = []
        prerequisites: dict[int, str] = {}
        for number, plan, progress in db.execute("SELECT id, plan, progress FROM task ORDER BY id DESC"):
            row = _present(kernel, state, f"W{number}", json.loads(plan), json.loads(progress), files=False)
            if row["current"] and row["status"] != "produced":
                # The browser polls this list. Hash shared prerequisites once per stage per request.
                stage = row["stage"]
                if stage not in prerequisites:
                    prerequisites[stage] = _prerequisite_issue(kernel, state, stage)
                if issue := prerequisites[stage]:
                    row.update(current=False, issue=issue)
            tasks.append(
                {
                    key: row[key]
                    for key in ("id", "owner", "objective", "status", "attempt", "current", "issue")
                }
                | {
                    "note": next((event["note"] for event in reversed(row["history"]) if event["note"]), ""),
                    "files": list(row["files"]),
                }
            )
        return sorted(tasks, key=lambda row: not row["current"] or row["status"] == "produced")


def obligations(
    kernel: Kernel, state: State, recorded: set[str]
) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    """Include current legacy work. Earlier accepted stages keep their historical decisions."""
    path = kernel.root / RECORD_DIR / "team-tasks.db"
    marker = kernel.root / RECORD_DIR / "continuity" / "team-register"
    if not path.is_file():
        if marker.exists() or path.is_symlink():
            raise KernelError("The required team task database is missing.")
        return []
    with _database(kernel) as db:
        rows = []
        for number, plan, progress in db.execute("SELECT id,plan,progress FROM task ORDER BY id"):
            assignment, work = json.loads(plan), json.loads(progress)
            if work.get("tracked") or f"W{number}" in recorded or assignment["stage"] not in state.gates:
                rows.append((f"W{number}", assignment, work))
        return rows
