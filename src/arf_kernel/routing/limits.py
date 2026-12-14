"""Study-wide durable worker reservations.

Each attempt and each broker call is charged before dispatch. Failed, expired,
interrupted and recovered attempts keep their charges. The host supplies the
approved limits for a new attempt. Existing tickets retain their own ceilings.
Wall limits are cooperative deadlines checked by workers, before tool calls and
at finish. Aggregate worker-seconds include overlapping parent and child time.
"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import Hold
from .policy import Grant, digest, normalized
from .secure_io import ledger_files

_MAX = 2**63 - 1
_SEC = 1_000_000_000
_KEYS = frozenset(
    {
        "study_attempts",
        "role_attempts",
        "model_attempts",
        "tool_calls",
        "role_tool_calls",
        "wall_seconds",
        "study_wall_seconds",
        "role_wall_seconds",
    }
)


def normalize(policy: Mapping[str, object]) -> dict[str, int]:
    """Allow positive integers only. Omitted limits have no ceiling."""
    if not isinstance(policy, Mapping) or set(policy) - _KEYS:
        raise Hold("Unknown resource limit.")
    result = {}
    for key, value in policy.items():
        if type(value) is not int or not 1 <= value <= _MAX:
            raise Hold(f"{key} must be a positive whole number or omitted.")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class Ticket:
    _nonce: str = field(repr=False)

    @property
    def id(self) -> str:
        return digest(self._nonce)


def _usage(value: int | None) -> int | None:
    if value is not None and (type(value) is not int or not 0 <= value <= _MAX):
        raise Hold("Use nonnegative token counts from provider usage reports only.")
    return value


def _lookup(grant: Grant) -> tuple[str, str]:
    if not grant.usable():
        raise Hold("A tool-capable model is required for a worker reservation.")
    return digest(normalized(grant.target.model)), digest(normalized(grant.identity))


class Limits:
    """Use a dedicated path in each protected study directory, outside the work products."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path).absolute()
        self.marker = self.path.with_name(self.path.name + ".identity")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        try:
            with ledger_files(self.path, self.marker) as fresh:
                if fresh:
                    self.marker.write_text(secrets.token_hex(32), encoding="ascii")
                if self.marker.stat().st_size != 64:
                    raise Hold("Invalid resource record identity.")
                identity = self.marker.read_text(encoding="ascii")
                db = sqlite3.connect(
                    self.path.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None
                )
                try:
                    db.row_factory = sqlite3.Row
                    db.execute("BEGIN IMMEDIATE")
                    if fresh:
                        db.execute("CREATE TABLE identity (key TEXT PRIMARY KEY)")
                        db.execute("INSERT INTO identity VALUES (?)", (identity,))
                        db.execute("""CREATE TABLE attempts (
                            id TEXT PRIMARY KEY, role TEXT NOT NULL, host TEXT NOT NULL,
                            model TEXT NOT NULL, name_id TEXT NOT NULL, model_id TEXT NOT NULL,
                            rules TEXT NOT NULL, started INTEGER NOT NULL, mono INTEGER NOT NULL,
                            elapsed INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'active',
                            calls INTEGER NOT NULL DEFAULT 0, in_tokens INTEGER, out_tokens INTEGER)""")
                        db.execute("PRAGMA user_version=1")
                    if (
                        db.execute("PRAGMA user_version").fetchone()[0] != 1
                        or db.execute("SELECT 1 FROM identity WHERE key=?", (identity,)).fetchone() is None
                    ):
                        raise Hold("Unexpected resource record or identity. Restore the study backup.")
                    if fresh:
                        # A refused first operation must leave a valid empty ledger.
                        db.commit()
                        db.execute("BEGIN IMMEDIATE")
                    yield db
                    db.commit()
                finally:
                    db.close()
        except (OSError, sqlite3.Error, ValueError, OverflowError) as exc:
            raise Hold("The study's resource history could not be read safely.") from exc

    @staticmethod
    def _clock(db: sqlite3.Connection) -> tuple[int, int]:
        # Track high-water values so a discontinuity cannot silently refund time.
        wall, mono = time.time_ns(), time.monotonic_ns()
        db.execute(
            "UPDATE attempts SET elapsed=MAX(elapsed,?-started,?-mono) WHERE status='active'", (wall, mono)
        )
        return wall, mono

    @staticmethod
    def _time_exhausted(db: sqlite3.Connection, role: str, rules: dict[str, int], elapsed: int = 0) -> bool:
        if elapsed >= rules.get("wall_seconds", _MAX) * _SEC:
            return True
        if "study_wall_seconds" in rules or "role_wall_seconds" in rules:
            total, local = db.execute(
                "SELECT COALESCE(SUM(elapsed),0),COALESCE(SUM(elapsed) FILTER (WHERE role=?),0) FROM attempts",
                (role,),
            ).fetchone()
            return bool(
                total >= rules.get("study_wall_seconds", _MAX) * _SEC
                or local >= rules.get("role_wall_seconds", _MAX) * _SEC
            )
        return False

    @classmethod
    def _tool_exhausted(cls, db: sqlite3.Connection, role: str, rules: dict[str, int]) -> bool:
        if "tool_calls" not in rules and "role_tool_calls" not in rules:
            return False
        total, local = db.execute(
            "SELECT COALESCE(SUM(calls),0),COALESCE(SUM(calls) FILTER (WHERE role=?),0) FROM attempts",
            (role,),
        ).fetchone()
        return bool(total >= rules.get("tool_calls", _MAX) or local >= rules.get("role_tool_calls", _MAX))

    @classmethod
    def _remaining(
        cls, db: sqlite3.Connection, role: str, ids: tuple[str, str], rules: dict[str, int]
    ) -> int:
        if not isinstance(role, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,127}", role):
            raise Hold("Use a named study role when reserving work.")
        if cls._time_exhausted(db, role, rules) or cls._tool_exhausted(db, role, rules):
            return 0
        study, local, model = db.execute(
            """SELECT COUNT(*),COUNT(*) FILTER (WHERE role=?),
               COUNT(*) FILTER (WHERE name_id IN (?,?) OR model_id IN (?,?)) FROM attempts""",
            (role, *ids, *ids),
        ).fetchone()
        return max(
            0,
            min(
                rules["study_attempts"] - study if "study_attempts" in rules else _MAX,
                rules["role_attempts"] - local if "role_attempts" in rules else _MAX,
                rules["model_attempts"] - model if "model_attempts" in rules else _MAX,
            ),
        )

    def remaining(self, role: str, grant: Grant, policy: Mapping[str, object]) -> int:
        """Available attempts for ranking. Only begin() reserves a slot."""
        rules = normalize(policy)
        with self._db() as db:
            self._clock(db)
            return self._remaining(db, role, _lookup(grant), rules)

    def begin(self, role: str, grant: Grant, policy: Mapping[str, object]) -> Ticket:
        rules = normalize(policy)
        ids = _lookup(grant)
        ticket = Ticket(secrets.token_hex(32))
        with self._db() as db:
            wall, mono = self._clock(db)
            if not self._remaining(db, role, ids, rules):
                db.commit()  # Retain the observed clock high-water mark.
                raise Hold("Resource limit reached. Review the study budget before starting more work.")
            db.execute(
                """INSERT INTO attempts(id,role,host,model,name_id,model_id,rules,started,mono)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (ticket.id, role, grant.target.host, grant.target.model, *ids, json.dumps(rules), wall, mono),
            )
        return ticket

    @staticmethod
    def _active(db: sqlite3.Connection, key: str) -> sqlite3.Row:
        row = db.execute("SELECT * FROM attempts WHERE id=? AND status='active'", (key,)).fetchone()
        if not isinstance(row, sqlite3.Row):
            raise Hold("This worker reservation has ended or is unknown.")
        return row

    @classmethod
    def _live(cls, db: sqlite3.Connection, ticket: Ticket) -> tuple[sqlite3.Row, dict[str, int], bool]:
        _, mono = cls._clock(db)
        row = cls._active(db, ticket.id)
        rules = normalize(json.loads(row["rules"]))
        expired = mono < row["mono"] or cls._time_exhausted(db, row["role"], rules, row["elapsed"])
        return row, rules, expired

    def check(self, ticket: Ticket) -> None:
        with self._db() as db:
            _, _, expired = self._live(db, ticket)
        if expired:
            raise Hold("Worker time limit reached. Reconcile this assignment before continuing.")

    def tool(self, ticket: Ticket) -> None:
        """Charge a broker call before dispatch, including delegation."""
        with self._db() as db:
            row, rules, expired = self._live(db, ticket)
            if expired:
                db.commit()  # Retain the observed clock high-water mark.
                raise Hold("Worker time limit reached before the tool call.")
            if self._tool_exhausted(db, row["role"], rules):
                db.commit()  # Retain the observed clock high-water mark.
                raise Hold("Tool call limit reached. No additional operation was sent.")
            db.execute("UPDATE attempts SET calls=calls+1 WHERE id=?", (ticket.id,))

    def finish(
        self, ticket: Ticket, *, ok: bool, input_tokens: int | None = None, output_tokens: int | None = None
    ) -> None:
        """Supply actual usage for the entire worker, never a token estimate."""
        if type(ok) is not bool:
            raise Hold("Worker completion needs an explicit outcome.")
        with self._db() as db:
            _, _, expired = self._live(db, ticket)
            status = "successful" if ok and not expired else "failed"
            db.execute(
                "UPDATE attempts SET status=?,in_tokens=?,out_tokens=? WHERE id=?",
                (status, _usage(input_tokens), _usage(output_tokens), ticket.id),
            )
        if expired and ok:
            raise Hold("The reply arrived after the worker's time limit.")

    def reconcile(self, ticket_id: str, *, confirmed_stopped: bool) -> None:
        """Host-only acknowledgement of an interrupted worker. Never refunds charges."""
        if confirmed_stopped is not True:
            raise Hold("Confirm that the interrupted worker stopped before reconciling it.")
        with self._db() as db:
            self._clock(db)
            self._active(db, ticket_id)
            db.execute("UPDATE attempts SET status='interrupted' WHERE id=?", (ticket_id,))

    def summary(self) -> dict[str, Any]:
        def empty() -> dict[str, int]:
            return dict.fromkeys(
                (
                    "attempts",
                    "tool_calls",
                    "active",
                    "successful",
                    "failed",
                    "interrupted",
                    "elapsed_ns",
                    "input_tokens",
                    "output_tokens",
                    "usage_reports",
                ),
                0,
            )

        result: dict[str, Any] = {**empty(), "pending": [], "by_role": {}, "by_model": {}}
        with self._db() as db:
            self._clock(db)
            for row in db.execute("SELECT * FROM attempts ORDER BY rowid"):
                group = result["by_role"].setdefault(row["role"], empty())
                model = result["by_model"].setdefault(row["host"] + "/" + row["model"], empty())
                for counts in (result, group, model):
                    counts["attempts"] += 1
                    counts[row["status"]] += 1
                    counts["tool_calls"] += row["calls"]
                    counts["elapsed_ns"] += row["elapsed"]
                    counts["input_tokens"] += row["in_tokens"] or 0
                    counts["output_tokens"] += row["out_tokens"] or 0
                    counts["usage_reports"] += int(
                        row["in_tokens"] is not None and row["out_tokens"] is not None
                    )
                if row["status"] == "active":
                    result["pending"].append(
                        {
                            "id": row["id"],
                            "role": row["role"],
                            "host": row["host"],
                            "model": row["model"],
                            "started_at": row["started"] / _SEC,
                            "tool_calls": row["calls"],
                        }
                    )
        return result
