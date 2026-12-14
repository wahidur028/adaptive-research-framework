"""Evidence-linked study notes. The separate journal cannot approve a gate or spend budget."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import permissions, research, retrieval
from .files import atomic_text
from .kernel import Kernel, KernelError, State
from .store import Store, StoreError

CATEGORIES = ("working", "episodic", "semantic", "procedural", "decision", "negative", "prospective")
READS = ("semantic", "search", "recall", "history", "failures", "pending", "conflicts", "health", "timeline")
REVIEW = ("verify", "reject", "invalidate", "supersede", "resolve")
FILTERS = ("category", "tag", "source", "author", "state", "confidence", "scope", "topic", "claim", "related")
OWNER = "researcher"
LEAD = permissions.LEAD
Row = dict[str, Any]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def local(k: Kernel, name: str) -> Path:
    path = k.root.resolve() / ".arf" / "continuity" / name
    if path.resolve() != path or path.is_symlink() or (path.is_file() and path.stat().st_nlink != 1):
        raise KernelError("Use regular local files in the study's continuity directory.")
    return path


def clean(value: Any, label: str, size: int, *, optional: bool = False) -> str:
    if not isinstance(value, str) or len(value) > size or (not optional and not value.strip()):
        raise KernelError(f"Enter {label} using at most {size} characters.")
    return " ".join(value.split())


@contextmanager
def journal(k: Kernel, write: bool = False) -> Iterator[Store | None]:
    path = local(k, "memory.db")
    if not write and not path.exists():
        yield None
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(
            Store.open(path) if path.exists() else Store.create(path, k.store.genesis, "memory-v1")
        ) as db:
            if db.rules != "memory-v1" or db.project != k.store.genesis or not db.verify():
                raise KernelError("Memory verification failed. Restore a matching study backup.")
            yield db
    except (sqlite3.Error, StoreError, OSError, ValueError, KeyError, TypeError) as exc:
        raise KernelError(
            "Cannot read or save study memory. Check the continuity directory and backup."
        ) from exc


def sources(k: Kernel, s: State) -> dict[str, Row]:
    result: dict[str, Row] = {}
    for event in k.store.events():
        row = event.body
        result[f"E{event.seq}"] = {"type": row["type"], "actor": row["actor"], "hash": event.hash}
    for kind, a in s.artifacts.items():
        result[kind] = {key: a[key] for key in ("sha256", "version", "path")}
    for jid, job in s.jobs.items():
        result[jid] = {
            "state": job["state"],
            "hash": research.digest({**job, "prerequisites": list(job["prerequisites"].values())}),
        }
    return result


def available(k: Kernel, s: State, source: str, ref: Row) -> bool:
    if source not in s.artifacts:
        return True
    return not research.changed_inputs(
        k.root, {ref["path"]: ref["sha256"], **s.artifacts[source].get("freeze", {}).get("inputs", {})}
    )


def labels(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [tag for tag in value.split(",") if tag.strip()]
    if not isinstance(value, list) or len(value) > 12:
        raise KernelError("Choose up to twelve memory tags.")
    return list(dict.fromkeys(clean(tag, "a tag", 48).casefold() for tag in value))


def _assertions(note: Row) -> Iterator[tuple[str, str, str]]:
    """Candidate contradictions only. Retain signs and units, require a common sentence frame."""
    if note["topic"]:
        yield "topic", " ".join(note["topic"].casefold().split()), note["text"].casefold()
    if note.get("claim"):
        yield "claim", " ".join(note["claim"].casefold().split()), note["value"].casefold()
    text = note["text"].casefold().replace("’", "'")
    text = re.sub(r"\b(can't|cannot)\b", "can not", text)
    text = re.sub(r"n't\b", " not", text)
    text = re.sub(r"\b(is|was|were|are|did|does|do|has|have|had)\b", "", text)
    polarity = re.findall(r"\b(?:not|never|no|without)\b", text)
    frame = re.sub(r"\b(?:not|never|no|without|with)\b", "", text)
    frame = re.sub(
        r"\b(passed|failed|increased|decreased|improved|worsened|enabled|disabled|true|false|higher|lower|positive|negative)\b",
        lambda m: paired(m.group(), polarity),
        frame,
    )
    frame = " ".join(re.findall(r"[\w%+.-]+", frame.rstrip(".!? ")))
    if len(frame.split()) >= 2:
        yield "polarity", frame, str(len(polarity) % 2)
    nums = re.findall(r"(?<!\w)[+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?", text)
    if len(nums) == 1:
        key = " ".join(
            re.sub(r"(?<!\w)[+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?", " <value> ", text).rstrip(".!? ").split()
        )
        if len(key.split()) >= 3:
            yield "number", key, nums[0]


def paired(word: str, polarity: list[str]) -> str:
    pairs = {
        "failed": "passed",
        "decreased": "increased",
        "worsened": "improved",
        "disabled": "enabled",
        "false": "true",
        "lower": "higher",
        "negative": "positive",
    }
    if word in pairs:
        polarity.append(word)
    return pairs.get(word, word)


def detect(notes: list[Row]) -> None:
    groups: dict[tuple[str, str, str], list[tuple[Row, str]]] = {}
    for note in notes:
        note["conflicts"] = []
        note["checks"] = []
        if note["state"] not in ("proposed", "verified") or note["stale"]:
            continue
        scope = note["author"] if note["scope"] == "reviewer" else note["scope"]
        for kind, key, value in _assertions(note):
            group = groups.setdefault((scope, kind, key), [])
            for other, previous in group:
                if (
                    value == previous
                    or other["id"] in note.get("distinct", [])
                    or note["id"] in other.get("distinct", [])
                ):
                    continue
                for a, b in ((note, other), (other, note)):
                    if b["id"] not in a["conflicts"]:
                        a["conflicts"].append(b["id"])
                    a["checks"].append({"other": b["id"], "rule": kind})
            group.append((note, value))


def select(items: list[Row], filters: Row) -> list[Row]:
    allowed = FILTERS
    for field, value in filters.items():
        if field not in allowed:
            raise KernelError("Choose a supported memory filter.")
        value = clean(value, "a short memory filter", 120, optional=True).casefold()
        if not value:
            continue
        if field == "tag":
            items = [n for n in items if value in n.get("tags", [])]
        else:
            items = [n for n in items if n.get(field, "").casefold() == value]
    return items


def transferable(note: Row) -> bool:
    return (
        note["usable"]
        and note["scope"] == "study"
        and note["category"] in ("procedural", "negative", "semantic")
    )


def rows(k: Kernel, s: State, actor: str = OWNER) -> list[Row]:
    """Replay the signed-off states. Compute freshness from live files, not from cached search results."""
    if actor not in (OWNER, LEAD, *permissions.TEAMS):
        raise KernelError("Unknown memory role.")
    notes: dict[str, Row] = {}
    with journal(k) as db:
        if db is None:
            return []
        refs = sources(k, s)
        for event in db.events():
            data = event.body
            key = data["id"]
            if data["action"] == "propose":
                notes[key] = {**data, "history": [], "author": data["actor"]}
            note = notes[key]
            note["history"].append(
                {
                    **{f: data.get(f, "") for f in ("actor", "action", "at", "reason", "replacement")},
                    "seq": event.seq,
                }
            )
            note.update(state=data["state"], updated=data["at"], revision=event.hash)
            if data["action"] == "distinguish":
                note.setdefault("distinct", []).append(data["replacement"])
            if data["action"] == "verify":
                note.update(verified_by=data["actor"], verified_at=data["at"])
    result = []
    validity: dict[str, bool] = {}
    for note in notes.values():
        author = note["author"]
        if note["scope"] == "private" and actor != OWNER:
            continue
        if actor in permissions.REVIEWERS and author != actor:
            continue
        if author in permissions.REVIEWERS and actor not in (author, OWNER):
            continue
        source = note["source"]
        if source not in validity:
            validity[source] = source in refs and available(k, s, source, refs[source])
        note["issues"] = []
        if not validity[source] or refs.get(source) != note["reference"]:
            note["issues"].append("Source changed or missing")
        if note["brief"] != s.brief_version:
            note["issues"].append("Brief changed")
        note["stale"] = bool(note["issues"])
        note["conflicts"] = []
        result.append(note)
    detect(result)
    for note in result:
        note["usable"] = note["state"] == "verified" and not note["stale"] and not note["conflicts"]
    if actor not in (OWNER, LEAD):
        # Compute conflicts even if a competing proposal is private to its author.
        result = [n for n in result if n["author"] == actor or n["state"] == "verified"]
        visible = {n["id"] for n in result}
        for note in result:
            note["conflicts"] = [key if key in visible else "pending review" for key in note["conflicts"]]
            for check in note["checks"]:
                if check["other"] not in visible:
                    check["other"] = "pending review"
            if "distinct" in note:
                note["distinct"] = [key for key in note["distinct"] if key in visible]
            if note["related"] not in visible:
                note["related"] = ""
    return list(reversed(result))


def add(k: Kernel, actor: str, values: Row) -> Row:
    with k.store.transaction():
        s = k.state()
        if actor != OWNER:
            k._agent_may_act(s)
        if actor not in (OWNER, LEAD, *permissions.TEAMS):
            raise KernelError("Unknown memory author.")
        category = values.get("category")
        confidence = values.get("confidence", "medium")
        if category not in CATEGORIES or confidence not in ("low", "medium", "high"):
            raise KernelError("Choose a memory category and confidence level.")
        source = clean(values.get("source"), "an artifact kind, run ID or ledger event ID", 120)
        ref = sources(k, s).get(source)
        if not ref or not available(k, s, source, ref):
            raise KernelError("Choose a current registered artifact, run ID or event such as E1.")
        if s.closed or s.paused:
            raise KernelError("Reopen or resume this study before proposing a memory.")
        if actor != OWNER and values.get("origin"):
            raise KernelError("Only the researcher can import a note.")
        if actor in permissions.REVIEWERS and not assigned(s, actor):
            raise KernelError("Reviewer notes require an assigned review.")
        text = clean(values.get("text"), "the observation", 2400)
        evidence = clean(values.get("evidence"), "an evidence locator or observation", 700)
        topic = clean(values.get("topic", ""), "an assertion key", 96, optional=True)
        related = clean(values.get("related", ""), "a related note ID", 32, optional=True)
        scope = "reviewer" if actor in permissions.REVIEWERS else "study"
        if values.get("private", False):
            if actor != OWNER or values.get("origin"):
                raise KernelError("Only the researcher can write private observations.")
            scope = "private"
        claim = clean(values.get("claim", ""), "a claim name", 120, optional=True)
        value = clean(values.get("value", ""), "a claim value", 200, optional=True)
        if bool(claim) != bool(value):
            raise KernelError("Enter both a claim and its value, or leave both blank.")
        tags = labels(values.get("tags", []))
        if related and not any(row["id"] == related and row["scope"] == scope for row in rows(k, s, actor)):
            raise KernelError("Choose a visible related memory.")
        with journal(k, True) as db:
            assert db is not None
            key = f"M{len(db) + 1:04d}"
            data = {
                "id": key,
                "action": "propose",
                "state": "proposed",
                "actor": actor,
                "at": now(),
                "category": category,
                "text": text,
                "source": source,
                "reference": ref,
                "evidence": evidence,
                "confidence": confidence,
                "brief": s.brief_version,
                "topic": topic,
                "related": related,
                "origin": values.get("origin", ""),
                "head": k.store.head().hash,
                "scope": scope,
                "tags": tags,
                "claim": claim,
                "value": value,
            }
            db.append(data)
        k.store.checkpoint_due = True
    return data


def assigned(s: State, actor: str) -> bool:
    from . import panel, spec

    current = panel.current(s)
    if (
        current
        and not current["decision"]
        and actor in (*panel.REVIEWERS, spec.PANEL_CHAIRS.get(s.panel_mode))
    ):
        return True
    return any(t["role"] == actor and not t["verdict"] for t in s.tickets.values())


def review(
    k: Kernel, actor: str, action: str, key: str, revision: str, reason: str, replacement: str = ""
) -> Row:
    with k.store.transaction():
        s = k.state()
        if actor != OWNER:
            k._agent_may_act(s)
        if s.closed or s.paused:
            raise KernelError("Reopen or resume this study before reviewing a memory.")
        options = {n["id"]: n for n in rows(k, s, actor)}
        note = options.get(key)
        if not note or note["revision"] != revision:
            raise KernelError("Memory changed or is unavailable. Read its history again.")
        if actor != OWNER and (
            actor != LEAD
            or note["category"] not in ("working", "prospective")
            or note["author"] == actor
            or note["origin"]
            or note["scope"] != "study"
        ):
            raise KernelError("The researcher must review this memory.")
        allowed = {
            "verify": ("proposed", "verified"),
            "reject": ("proposed", "rejected"),
            "invalidate": ("verified", "invalidated"),
            "supersede": ("verified", "superseded"),
            "resolve": ("verified", "resolved"),
        }
        if action not in allowed or note["state"] != allowed[action][0]:
            raise KernelError("This review no longer applies.")
        if action == "verify" and note["stale"]:
            raise KernelError("The evidence or brief changed. Submit a new proposal.")
        if action == "resolve" and note["category"] != "prospective":
            raise KernelError("Only a future commitment can be marked complete.")
        if action == "supersede":
            target = options.get(replacement)
            if (
                not target
                or target == note
                or target["state"] != "verified"
                or target["stale"]
                or target["scope"] != note["scope"]
                or (actor != OWNER and target["category"] != note["category"])
                or (note["scope"] == "reviewer" and target["author"] != note["author"])
            ):
                raise KernelError("Name another current, verified memory as the replacement.")
        data = {
            "id": key,
            "at": now(),
            "action": action,
            "state": allowed[action][1],
            "actor": actor,
            "reason": clean(reason, "the review reason", 700),
            "replacement": replacement if action == "supersede" else "",
            "head": k.store.head().hash,
        }
        with journal(k, True) as db:
            assert db is not None
            db.append(data)
        k.store.checkpoint_due = True
    return data


def distinguish(k: Kernel, actor: str, data: Row) -> Row:
    """Allow one pair of verified observations to coexist. The original notes remain immutable."""
    if actor != OWNER:
        raise KernelError("Only the researcher can resolve a false positive.")
    with k.store.transaction():
        s = k.state()
        if s.closed or s.paused:
            raise KernelError("Reopen or resume this study before reviewing a memory.")
        notes = {n["id"]: n for n in rows(k, s)}
        a = notes.get(str(data.get("id", "")))
        b = notes.get(str(data.get("other", "")))
        if (
            not a
            or not b
            or a["state"] != "verified"
            or b["state"] != "verified"
            or a["revision"] != data.get("revision")
            or b["revision"] != data.get("other_revision")
            or b["id"] not in a["conflicts"]
        ):
            raise KernelError("Review both current verified records before distinguishing their contexts.")
        decision = {
            "action": "distinguish",
            "id": a["id"],
            "replacement": b["id"],
            "other_revision": b["revision"],
            "state": "verified",
            "actor": actor,
            "at": now(),
            "reason": clean(data.get("reason"), "why the contexts differ", 700),
            "head": k.store.head().hash,
        }
        with journal(k, True) as db:
            assert db is not None
            db.append(decision)
        k.store.checkpoint_due = True
    return decision


def ranked(notes: list[Row], query: str) -> list[Row]:
    """Index only the rows this caller can read. No shared cache or query operators from callers."""
    words = list(dict.fromkeys(re.findall(r"\w+", query.casefold())[:16]))
    if not words:
        return notes if not query.strip() else []
    docs = [
        " ".join(
            n.get(f, "")
            for f in (
                "id",
                "text",
                "topic",
                "evidence",
                "source",
                "category",
                "author",
                "related",
                "claim",
                "value",
            )
        )
        + " "
        + " ".join(n.get("tags", []))
        for n in notes
    ]
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE hits USING fts5(body,tokenize='porter unicode61')")
            db.executemany("INSERT INTO hits(rowid,body) VALUES (?,?)", enumerate(docs, 1))
            expr = " OR ".join(f'"{word}"*' for word in words)
            return [
                notes[i - 1]
                for (i,) in db.execute(
                    "SELECT rowid FROM hits WHERE hits MATCH ? ORDER BY bm25(hits),rowid", (expr,)
                )
            ]
    except sqlite3.OperationalError:
        return [n for n, doc in zip(notes, docs, strict=True) if any(w in doc.casefold() for w in words)]


def timeline(event: Any) -> Row:
    # Explicit allowlist. No prompts, shell commands, hidden reviews or raw provider streams.
    body = event.body
    fields = body["data"]
    kind = body["type"]
    allowed: tuple[str, ...] = (
        "kind",
        "version",
        "stage",
        "job",
        "actual",
        "exit_code",
        "change",
        "decision",
        "finding",
        "severity",
        "mode",
        "outcome",
        "question",
    )
    if kind in ("instruction.add", "question.ask", "question.answer", "change.request", "finding.open"):
        allowed += ("text",)
    detail = " · ".join(f"{key} {str(fields[key])[:320]}" for key in allowed if key in fields)
    return {
        "id": f"E{event.seq}",
        "category": "episodic",
        "text": (kind + " · " + detail).rstrip(" ·"),
        "author": body["actor"],
        "hash": event.hash,
    }


def query(
    k: Kernel,
    actor: str,
    mode: str,
    term: str = "",
    limit: int = 50,
    offset: int = 0,
    *,
    filters: Row | None = None,
) -> Row:
    if (
        mode not in READS
        or not isinstance(term, str)
        or len(term) > 500
        or type(limit) is not int
        or not 1 <= limit <= 100
        or type(offset) is not int
        or offset < 0
    ):
        raise KernelError("Choose a memory view, short query and a limit from 1 to 100.")
    if actor not in (OWNER, LEAD, *permissions.TEAMS):
        raise KernelError("Unknown memory role.")
    with k.store.transaction():
        s = k.state()
        if mode == "timeline":
            if actor not in (LEAD, OWNER):
                raise KernelError("The study timeline is for the researcher and Research Lead.")
            items = [
                timeline(event)
                for event in k.store.events()
                if event.body["type"] not in ("panel.review", "panel.recheck")
            ]
            items.reverse()
        else:
            items = rows(k, s, actor)
        if mode == "failures":
            items = [n for n in items if n["category"] == "negative"]
        if mode == "pending":
            items = [
                n
                for n in items
                if n["state"] == "proposed" or (n["category"] == "prospective" and n["state"] == "verified")
            ]
        if mode == "conflicts":
            items = [n for n in items if n["conflicts"]]
        if mode == "health":
            items = [n for n in items if n["stale"] or n["conflicts"] or n["state"] == "proposed"]
        if mode in ("recall", "semantic"):
            items = [n for n in items if n["usable"]]
        items = select(items, filters or {})
        engine = "Keyword search"
        if mode == "semantic":
            items, engine = retrieval.rank(items, term, ranked(items, term))
        elif mode == "history" and term:
            items = [n for n in items if n["id"] == term.strip().upper()]
        else:
            items = ranked(items, term)
        return {
            "engine": engine,
            "items": items[offset : offset + limit],
            "total": len(items),
            "offset": offset,
            "head": k.store.head().hash,
        }


def export(k: Kernel) -> str:
    with k.store.transaction():
        records = rows(k, k.state(), LEAD)
        for cat in CATEGORIES:
            blocks = [
                f"# {cat.title()} memory\n\nGenerated view. Only current, reviewed statements are included."
            ]
            for n in records:
                if n["category"] == cat and n["usable"]:
                    structured = []
                    if n.get("tags"):
                        structured.append("Tags · " + ", ".join(n["tags"]))
                    if n.get("claim"):
                        structured.append(f"Claim · {n['claim']} = {n['value']}")
                    if n.get("origin"):
                        structured.append(f"Imported · {n['origin']['project']} · {n['origin']['id']}")
                    metadata = "".join("\n\n    " + text for text in structured)
                    blocks.append(
                        f"## {n['id']}\n\n    {n['text']}{metadata}\n\n    {n['source']} · {n['evidence']}\n\nReviewed by {n['verified_by']} on {n['verified_at']}."
                    )
            atomic_text(local(k, f"knowledge/{cat}.md"), "\n\n".join(blocks) + "\n")
    return "Exported seven Markdown views to .arf/continuity/knowledge. Regenerate after changes."
