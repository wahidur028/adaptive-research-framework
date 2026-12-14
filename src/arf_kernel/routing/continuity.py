"""Durable per-assignment handoffs. The study checklist still owns completion.

The host passes a snapshot of relevant evidence, job and approval state. Before
issuing a side effect, commit its intent. A missing acknowledgement must survive
a process restart. Only an explicit researcher reconciliation can clear it.
Never persist prompts, tool arguments, responses, account bindings or tokens.
"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import LEAD, Hold
from .policy import Grant, digest

Row = dict[str, Any]
_UNSAFE = {"issuing", "uncertain"}
_TOOLS = {"arf_command", "arf_read_file", "arf_list_files", "arf_write_file", "arf_assign_team"}
_COMMANDS = {
    "todo": {"read", "start", "child", "submit", "verify", "return", "partial", "block", "assign", "add"},
    "task": {"assign", "start", "finish", "retry", "checkpoint", "block"},
    "job": {"reserve", "settle", "result", "dispatch", "cancel"},
    "finding": {"open", "resolve"},
    "review": {"request", "submit"},
}
_BAD = "The worker handoff record is missing or damaged. Recover the matching study backup."


@dataclass(slots=True)
class Checkpoint:
    """A short-lived worker capability. Never send the object itself to the model."""

    key: str
    role: str
    ids: tuple[str, ...]
    revision: int
    handoff: str
    _lease: str = field(repr=False)


def _snapshot(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Hold("A current evidence and run snapshot is required.")
    return digest(value)


def _label(operation: str) -> str:
    # Accept only known operations. Ignore all free text, including CLI arguments.
    if operation in _TOOLS:
        return operation
    words = operation.split(maxsplit=2)
    if len(words) >= 2 and words[1] in _COMMANDS.get(words[0], set()):
        return " ".join(words[:2])
    return "broker action"


def _model(grant: Grant) -> str:
    value = grant.target.model
    if re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,160}", value) and not re.search(
        r"(?i)(?:token|password|bearer|credential|secret|api[-_]?key|(?:^|/)sk-)", value
    ):
        return value
    return "model " + digest(value)[:12]


def _scope(role: str, ids: tuple[str, ...]) -> tuple[str, tuple[str, ...]]:
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,79}", role):
        raise Hold("Invalid worker role.")
    if (not ids and role != LEAD) or any(not re.fullmatch(r"[TW][0-9]{1,18}", key) for key in ids):
        raise Hold("Use registered task IDs for worker checkpoints.")
    ordered = tuple(sorted(set(ids)))
    return digest([role, ordered]), ordered


def _summarize(row: Row) -> str:
    # A capped listing keeps a very large assignment out of the next context.
    def show(keys: list[str]) -> str:
        return ", ".join(keys[:40]) + (f" and {len(keys) - 40} more" if len(keys) > 40 else "")

    tasks = show(row["ids"]) or "study coordination"
    evidence = show(row["evidence"]) or "none recorded"
    return (
        f"Worker handoff · {row['role']} · {tasks}. Previous worker · {row['host']} / {row['model']}. "
        f"Checkpoint · {row['status']}. Acknowledged actions · {row['count']}. "
        f"Last operation · {row['operation'] or 'none'}. Evidence and run IDs · {evidence}. "
        "Outstanding work · inspect current task states, submissions and active runs. "
        "Do not repeat a completed action or start another run on the basis of this handoff. "
        "These receipts never verify the assignment."
    )


class Checkpoints:
    """One store per study. Host-only methods receive trusted roles and grant decisions."""

    def __init__(self, path: Path) -> None:
        self.path = path.absolute()
        self.marker = self.path.with_name(self.path.name + ".identity")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        try:
            if (
                self.path.parent.resolve() != self.path.parent
                or self.path.is_symlink()
                or self.marker.is_symlink()
                or self.marker.exists()
                and not self.path.exists()
            ):
                raise Hold(_BAD)
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                self.path.touch(mode=0o600, exist_ok=False)
                new = True
            except FileExistsError:
                if not self.path.is_file() or self.path.stat().st_nlink != 1:
                    raise Hold(_BAD) from None
                new = False
            db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
            try:
                db.execute("BEGIN IMMEDIATE")
                if new:
                    identity = secrets.token_hex(32)
                    self.marker.touch(mode=0o600, exist_ok=False)
                    self.marker.write_text(identity, encoding="ascii")
                    db.execute("CREATE TABLE study(id TEXT PRIMARY KEY,heads TEXT NOT NULL)")
                    db.execute("INSERT INTO study VALUES (?,?)", (identity, digest([identity, []])))
                    db.execute("CREATE TABLE frames(key TEXT PRIMARY KEY, payload TEXT, seal TEXT)")
                    db.execute("PRAGMA user_version=1")
                    # A rejected first attempt may roll back its work, never the schema.
                    db.commit()
                    db.execute("BEGIN IMMEDIATE")
                if (
                    not self.marker.is_file()
                    or self.marker.stat().st_nlink != 1
                    or self.marker.stat().st_size != 64
                    or db.execute("PRAGMA user_version").fetchone()[0] != 1
                    or db.execute("SELECT id FROM study").fetchall()
                    != [(self.marker.read_text(encoding="ascii"),)]
                ):
                    raise Hold(_BAD)
                yield db
                db.commit()
            finally:
                db.close()
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
            raise Hold(_BAD) from exc

    @staticmethod
    def _heads(db: sqlite3.Connection) -> str:
        identity = db.execute("SELECT id FROM study").fetchone()[0]
        return digest([identity, db.execute("SELECT key,seal FROM frames ORDER BY key").fetchall()])

    @staticmethod
    def _rows(db: sqlite3.Connection) -> dict[str, Row]:
        if db.execute("SELECT heads FROM study").fetchone()[0] != Checkpoints._heads(db):
            raise Hold(_BAD)
        rows: dict[str, Row] = {}
        for key, payload, seal in db.execute("SELECT key,payload,seal FROM frames ORDER BY key"):
            if digest([key, payload]) != seal:
                raise Hold(_BAD)
            rows[key] = json.loads(payload)
        return rows

    @staticmethod
    def _save(db: sqlite3.Connection, key: str, row: Row) -> None:
        row["revision"] += 1
        payload = json.dumps(row, sort_keys=True)
        db.execute("INSERT OR REPLACE INTO frames VALUES(?,?,?)", (key, payload, digest([key, payload])))
        db.execute("UPDATE study SET heads=?", (Checkpoints._heads(db),))

    @contextmanager
    def _current(self, cp: Checkpoint) -> Iterator[tuple[Row, dict[str, Row]]]:
        with self._db() as db:
            all_rows = self._rows(db)
            row = all_rows.get(cp.key)
            if (
                not row
                or row["revision"] != cp.revision
                or row["lease"] != digest(cp._lease)
                or cp.role != row["role"]
                or list(cp.ids) != row["ids"]
            ):
                raise Hold("The worker checkpoint is no longer current.")
            yield row, all_rows
            self._save(db, cp.key, row)
        cp.revision = row["revision"]

    def begin(
        self,
        role: str,
        ids: tuple[str, ...],
        grant: Grant,
        snapshot: str,
        *,
        fallback: bool = False,
        approved: bool = False,
    ) -> Checkpoint:
        """Capture a new attempt and expose only the same role and assignment's handoff."""
        scope, ids = _scope(role, ids)
        snap = _snapshot(snapshot)
        if not grant.usable() or (fallback and approved is not True):
            raise Hold("An approved, eligible worker is required before resuming.")
        lease = secrets.token_hex(24)
        with self._db() as db:
            rows = self._rows(db)
            key = digest([db.execute("SELECT id FROM study").fetchone()[0], scope])
            old = rows.get(key)
            if any(r["status"] in _UNSAFE for r in rows.values()):
                raise Hold("An unconfirmed action needs researcher reconciliation before more work starts.")
            # A differently grouped assignment must not bypass an interrupted
            # worker's snapshot or inherit the handoff for somebody else's task.
            if any(
                other != key
                and r["role"] == role
                and r["status"] in {"running", "interrupted"}
                and set(ids).intersection(r["ids"])
                for other, r in rows.items()
            ):
                raise Hold("Resume the original task group or reconcile it before regrouping.")
            if old and old["status"] == "running":
                raise Hold("The previous worker is active or was interrupted. Check it before resuming.")
            resume = old if old and old["status"] != "returned" else None
            if fallback and not resume:
                raise Hold("There is no matching interrupted assignment for this fallback.")
            if resume:
                if resume["snapshot"] != snap:
                    raise Hold("Evidence or runs changed. Reconcile the current assignment before resuming.")
                # After an exhausted backup the researcher may reconcile the
                # assignment and return to the host's approved primary worker.
                if (
                    resume["grant"] != grant.stamp
                    and resume["status"] != "reconciled"
                    and (fallback is not True or approved is not True)
                ):
                    raise Hold("Reconcile this assignment or use an explicitly approved fallback.")
            row: Row = {
                "role": role,
                "ids": ids,
                "grant": grant.stamp,
                "host": grant.target.host,
                "model": _model(grant),
                "snapshot": snap,
                "lease": digest(lease),
                "status": "running",
                "revision": old["revision"] if old else 0,
                "count": resume["count"] if resume else 0,
                "operation": resume["operation"] if resume else "",
                "evidence": resume["evidence"] if resume else [],
            }
            self._save(db, key, row)
            handoff = _summarize(resume) if resume else ""
        return Checkpoint(key, role, ids, row["revision"], handoff, lease)

    def before(self, cp: Checkpoint, operation: str, snapshot: str) -> None:
        """Record intent before the broker receives any side effect."""
        with self._current(cp) as (row, rows):
            if row["status"] != "running" or any(r["status"] in _UNSAFE for r in rows.values()):
                raise Hold("Reconcile the pending action before another operation.")
            if row["snapshot"] != _snapshot(snapshot):
                raise Hold("The assignment changed before dispatch. Reconcile its evidence and runs.")
            row.update(status="issuing", operation=_label(operation))

    def after(self, cp: Checkpoint, snapshot: str, *, evidence: tuple[str, ...] = ()) -> None:
        """Call only for a definite result. Track identifiers, never the response body."""
        with self._current(cp) as (row, _):
            if row["status"] != "issuing":
                raise Hold("No action is awaiting acknowledgement.")
            known = set(row["evidence"])
            known.update(k for k in evidence if isinstance(k, str) and re.fullmatch(r"[ETWJ][0-9]{1,18}", k))
            row.update(
                status="running", snapshot=_snapshot(snapshot), count=row["count"] + 1, evidence=sorted(known)
            )

    def refresh(self, cp: Checkpoint, snapshot: str) -> None:
        """Host confirms the lead's changed snapshot after a delegated worker returns."""
        with self._current(cp) as (row, rows):
            if (
                cp.role != LEAD
                or row["status"] != "running"
                or any(r["status"] in _UNSAFE for r in rows.values())
            ):
                raise Hold("Only the lead can refresh after a resolved delegation.")
            row["snapshot"] = _snapshot(snapshot)

    def finish(self, cp: Checkpoint, snapshot: str, *, ok: bool) -> None:
        """A return records worker progress only. It never closes an ARF task."""
        with self._current(cp) as (row, _):
            if row["status"] == "issuing":
                row["status"] = "uncertain"
            elif row["status"] == "running":
                row["status"] = (
                    "returned" if ok is True and row["snapshot"] == _snapshot(snapshot) else "interrupted"
                )
            else:
                raise Hold("Worker already stopped.")
            row["lease"] = ""
        if ok and row["status"] != "returned":
            raise Hold("Worker outcome or current evidence needs reconciliation.")

    def pending(self, role: str | None = None) -> list[Row]:
        """Only the trusted study coordinator or researcher may request all roles."""
        with self._db() as db:
            return [
                {"key": key, **{k: v for k, v in row.items() if k not in {"lease", "grant", "snapshot"}}}
                for key, row in self._rows(db).items()
                if row["status"] != "returned" and (role is None or row["role"] == role)
            ]

    def reconcile(self, key: str, expected: int, snapshot: str, *, confirmed: bool) -> None:
        """The authenticated researcher checked the broker result, runs and worker shutdown."""
        with self._db() as db:
            row = self._rows(db).get(key)
            if (
                confirmed is not True
                or type(expected) is not int
                or not row
                or row["revision"] != expected
                or row["status"] == "returned"
            ):
                raise Hold("Review the current worker checkpoint and confirm reconciliation.")
            row.update(status="reconciled", snapshot=_snapshot(snapshot), lease="")
            self._save(db, key, row)
