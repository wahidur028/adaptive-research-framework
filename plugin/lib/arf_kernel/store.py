"""The project record: an append-only, hash-chained event log in one SQLite file.

What it gives (verification report, T1 and T2): starting from a tagged genesis
record, an edited, removed, inserted or reordered event is detected by
``verify``. A log that was cut short, or rewritten with every later hash
recomputed, is detected only up to the newest *authentic anchor*: a copy of
``(seq, hash)`` kept where the agent cannot write. The store hands out anchors.
Keeping them safe is the caller's job, and on a real host that is assumption A3.

What it does not give: it does not judge events. Authority, gates and budgets
are decided by the kernel before it calls ``append``.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .encoding import EncodingError, decode, encode

EVENT_DOMAIN = b"arf.event.v1\x00"
GENESIS_DOMAIN = b"arf.genesis.v1\x00"

_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE events (
    seq  INTEGER PRIMARY KEY,
    prev TEXT NOT NULL,
    body BLOB NOT NULL,
    hash TEXT NOT NULL
);
CREATE TRIGGER events_no_update BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'the event log is append-only'); END;
CREATE TRIGGER events_no_delete BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT, 'the event log is append-only'); END;
"""


class StoreError(Exception):
    """The store cannot do what was asked."""


@dataclass(frozen=True)
class Event:
    seq: int
    prev: str
    body: dict[str, Any]
    hash: str


@dataclass(frozen=True)
class Anchor:
    """A copy of the head, to be kept where the agent cannot write."""

    seq: int
    hash: str


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    reason: str = ""
    seq: int | None = None  # the first event at which the check failed, if any

    def __bool__(self) -> bool:
        return self.ok


def genesis_hash(project: str, rules: str) -> str:
    """Hash of the empty log. It binds the log to one project and one rule version."""
    return hashlib.sha256(GENESIS_DOMAIN + encode({"project": project, "rules": rules})).hexdigest()


def event_hash(seq: int, prev: str, body: dict[str, Any]) -> str:
    return hashlib.sha256(EVENT_DOMAIN + encode({"seq": seq, "prev": prev, "body": body})).hexdigest()


class Store:
    """One project's record. Use ``Store.create`` once, then ``Store.open``."""

    def __init__(self, connection: sqlite3.Connection, project: str, rules: str) -> None:
        self._db = connection
        self._in_transaction = False
        self.checkpoint_due = False
        self.checkpoint_root: Path | None = None
        self.project = project
        self.rules = rules
        self.genesis = genesis_hash(project, rules)

    # ---- opening -------------------------------------------------------------

    @classmethod
    def create(cls, path: str | Path, project: str, rules: str) -> Store:
        path = Path(path)
        if path.exists():
            raise StoreError(f"refusing to create over an existing file: {path}")
        db = sqlite3.connect(path, isolation_level=None)
        db.executescript(_SCHEMA)
        db.execute("INSERT INTO meta VALUES ('project', ?), ('rules', ?)", (project, rules))
        return cls(db, project, rules)

    @classmethod
    def open(cls, path: str | Path) -> Store:
        path = Path(path)
        if not path.exists():
            raise StoreError(f"no store at {path}")
        db = sqlite3.connect(path, isolation_level=None, timeout=30)
        try:
            meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
            return cls(db, meta["project"], meta["rules"])
        except (sqlite3.DatabaseError, KeyError) as exc:
            db.close()
            raise StoreError(f"not an ARF store: {path}") from exc

    def close(self) -> None:
        self._db.close()

    # ---- reading -------------------------------------------------------------

    def head(self) -> Anchor:
        """The current end of the log. For the empty log this is (0, genesis)."""
        row = self._db.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        return Anchor(0, self.genesis) if row is None else Anchor(int(row[0]), str(row[1]))

    def __len__(self) -> int:
        return self.head().seq

    def events(self) -> Iterator[Event]:
        """Events in order, exactly as stored. Call ``verify`` before trusting them."""
        for seq, prev, body, digest in self._db.execute(
            "SELECT seq, prev, body, hash FROM events ORDER BY seq"
        ):
            yield Event(int(seq), str(prev), decode(bytes(body)), str(digest))

    # ---- writing -------------------------------------------------------------

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Hold the write lock from the first read of a command to its append (assumption A8).

        Another process that wants to write waits here. Without this, two agents could both
        read "30 of 40 committed" and both reserve 10 more.
        """
        if self._in_transaction:
            yield
            return
        self._db.execute("BEGIN IMMEDIATE")
        self._in_transaction = True
        self.checkpoint_due = False
        try:
            yield
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        finally:
            self._in_transaction = False

        if self.checkpoint_due and self.checkpoint_root is not None:
            from .continuity import after_write

            self.checkpoint_due = False
            after_write(self.checkpoint_root)

    def append(self, body: dict[str, Any]) -> Event:
        """Add one event at the end, in one transaction (assumption A8)."""
        if not isinstance(body, dict):
            raise StoreError("an event body must be an object")
        try:
            data = encode(body)
        except EncodingError as exc:
            raise StoreError(f"event body refused: {exc}") from exc
        with self.transaction():
            last = self.head()
            seq = last.seq + 1
            digest = event_hash(seq, last.hash, body)
            self._db.execute("INSERT INTO events VALUES (?, ?, ?, ?)", (seq, last.hash, data, digest))
            self.checkpoint_due = True
        return Event(seq, last.hash, decode(data), digest)

    # ---- checking ------------------------------------------------------------

    def verify(self, anchors: Iterable[Anchor] = ()) -> VerifyResult:
        """Check every link from the genesis record, then every anchor.

        Without an anchor this cannot see a log that was cut short or rewritten
        to its end. Pass every authentic anchor you hold.
        """
        prev = self.genesis
        hashes = [self.genesis]  # hashes[k] is the head after k events
        expected = 1
        rows = self._db.execute("SELECT seq, prev, body, hash FROM events ORDER BY seq")
        for seq, stored_prev, raw, digest in rows:
            if seq != expected:
                return VerifyResult(False, f"expected event {expected}, found {seq}", expected)
            if stored_prev != prev:
                return VerifyResult(False, "link to the previous event is broken", seq)
            try:
                body = decode(bytes(raw))
            except EncodingError as exc:
                return VerifyResult(False, f"stored body is not canonical: {exc}", seq)
            if not isinstance(body, dict) or digest != event_hash(seq, prev, body):
                return VerifyResult(False, "hash does not match the event", seq)
            prev = digest
            hashes.append(digest)
            expected += 1
        for anchor in anchors:
            if anchor.seq < 0 or anchor.seq >= len(hashes):
                return VerifyResult(False, f"the log is shorter than anchor {anchor.seq}", anchor.seq)
            if hashes[anchor.seq] != anchor.hash:
                return VerifyResult(False, f"the log does not match anchor {anchor.seq}", anchor.seq)
        return VerifyResult(True)
