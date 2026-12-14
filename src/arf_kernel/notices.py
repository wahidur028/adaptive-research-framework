"""Durable browser notification cursors. This store grants no research authority."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager

from . import home


@contextmanager
def _database() -> Iterator[sqlite3.Connection]:
    folder = home.home()
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "run-notices.db", timeout=5, isolation_level=None)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS notice (study TEXT PRIMARY KEY, seen INTEGER NOT NULL, held INTEGER NOT NULL)"
        )
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


def _read(db: sqlite3.Connection, study: str, initial: int) -> tuple[int, bool]:
    db.execute("INSERT OR IGNORE INTO notice VALUES (?, ?, 0)", (study, initial))
    seen, held = db.execute("SELECT seen, held FROM notice WHERE study = ?", (study,)).fetchone()
    return int(seen), bool(held)


def advance(study: str, initial: int, deliver: Callable[[int, bool], tuple[int, bool]]) -> bool:
    """Advance only when the pending notice was handled, with one page writer at a time."""
    with _database() as db:
        seen, held = _read(db, study, initial)
        current, delivered = deliver(seen, held)
        if current > seen:
            db.execute("UPDATE notice SET seen = ? WHERE study = ?", (current, study))
        return delivered


def hold(study: str, latest: int, held: bool) -> None:
    with _database() as db:
        seen, was_held = _read(db, study, latest)
        if held or was_held:
            seen = max(seen, latest)
        db.execute("UPDATE notice SET seen = ?, held = ? WHERE study = ?", (seen, int(held), study))


def forget(study: str) -> None:
    """A new study at a reused path must never inherit an old delivery cursor."""
    with _database() as db:
        db.execute("DELETE FROM notice WHERE study = ?", (study,))
