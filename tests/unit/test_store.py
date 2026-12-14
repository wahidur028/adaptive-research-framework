"""The record store: what verify detects, and what it cannot detect without an anchor."""

import sqlite3
from pathlib import Path

import pytest

from arf_kernel.encoding import encode
from arf_kernel.store import Anchor, Store, StoreError, event_hash, genesis_hash


def _store(tmp_path: Path, n: int = 0) -> Store:
    store = Store.create(tmp_path / "record.db", "demo", "v1")
    for i in range(1, n + 1):
        store.append({"type": "note", "n": i})
    return store


def _raw(tmp_path: Path) -> sqlite3.Connection:
    """A direct connection with the append-only triggers removed: what an attacker with file access has."""
    db = sqlite3.connect(tmp_path / "record.db", isolation_level=None)
    db.execute("DROP TRIGGER IF EXISTS events_no_update")
    db.execute("DROP TRIGGER IF EXISTS events_no_delete")
    return db


# ---- reference values from the verification package --------------------------


def test_hashes_match_the_checked_reference_script() -> None:
    # Printed by chain_check.py (verification revision 2) for the same inputs.
    genesis = "250e07f3b5dc8dbdc32a46fc1ab97202e3302a17eee5d3351643e27177082ee4"
    body = {"type": "project.init", "n": 1, "ok": True, "tags": ["a", "b"], "note": None}
    assert genesis_hash("demo", "v1") == genesis
    assert event_hash(1, genesis, body) == "8351648f93d68ff33cc3b198653bd904f2a9a5bb32f0f21121108254671d6a30"


# ---- the empty log and the genesis record ------------------------------------


def test_empty_log_verifies_and_its_head_is_the_genesis_hash(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.head() == Anchor(0, genesis_hash("demo", "v1"))
    assert len(store) == 0
    assert store.verify()


def test_genesis_differs_by_project_and_by_rule_version() -> None:
    assert len({genesis_hash("a", "v1"), genesis_hash("b", "v1"), genesis_hash("a", "v2")}) == 3


def test_an_event_hash_never_equals_the_genesis_hash(tmp_path: Path) -> None:
    store = _store(tmp_path, 5)
    assert all(e.hash != store.genesis for e in store.events())


def test_an_emptied_log_is_refused_against_an_anchor(tmp_path: Path) -> None:
    store = _store(tmp_path, 3)
    anchor = store.head()
    _raw(tmp_path).execute("DELETE FROM events")
    assert store.verify()  # the limit: no anchor, nothing to compare with
    assert not store.verify([anchor])


# ---- appending ----------------------------------------------------------------


def test_append_links_each_event_to_the_one_before(tmp_path: Path) -> None:
    store = _store(tmp_path)
    first = store.append({"type": "a"})
    second = store.append({"type": "b"})
    assert (first.seq, first.prev) == (1, store.genesis)
    assert (second.seq, second.prev) == (2, first.hash)
    assert store.head() == Anchor(2, second.hash)
    assert [e.body for e in store.events()] == [{"type": "a"}, {"type": "b"}]
    assert store.verify()


@pytest.mark.parametrize("bad", [{"x": 0.5}, {"é": 1}, ["not", "an", "object"], "text"])
def test_append_refuses_bodies_outside_the_canonical_subset(tmp_path: Path, bad: object) -> None:
    store = _store(tmp_path, 1)
    with pytest.raises(StoreError):
        store.append(bad)  # type: ignore[arg-type]
    assert len(store) == 1 and store.verify()


def test_the_record_survives_closing_and_opening(tmp_path: Path) -> None:
    store = _store(tmp_path, 4)
    head = store.head()
    store.close()
    again = Store.open(tmp_path / "record.db")
    assert (again.project, again.rules, again.head()) == ("demo", "v1", head)
    assert again.verify([head])


def test_create_refuses_an_existing_file_and_open_refuses_a_missing_one(tmp_path: Path) -> None:
    _store(tmp_path)
    with pytest.raises(StoreError):
        Store.create(tmp_path / "record.db", "demo", "v1")
    with pytest.raises(StoreError):
        Store.open(tmp_path / "missing.db")
    (tmp_path / "other.db").write_bytes(b"not a database")
    with pytest.raises(StoreError):
        Store.open(tmp_path / "other.db")


def test_the_normal_connection_cannot_update_or_delete(tmp_path: Path) -> None:
    _store(tmp_path, 2)
    db = sqlite3.connect(tmp_path / "record.db", isolation_level=None)
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("UPDATE events SET hash = 'x' WHERE seq = 1")
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("DELETE FROM events WHERE seq = 2")


# ---- edits that leave the stored hashes alone (T1) ----------------------------


def test_an_edited_body_is_detected_at_its_event(tmp_path: Path) -> None:
    store = _store(tmp_path, 6)
    _raw(tmp_path).execute("UPDATE events SET body = ? WHERE seq = 3", (encode({"type": "note", "n": 99}),))
    result = store.verify()
    assert not result and result.seq == 3


def test_a_body_stored_in_another_spelling_is_detected(tmp_path: Path) -> None:
    store = _store(tmp_path, 3)
    _raw(tmp_path).execute("UPDATE events SET body = ? WHERE seq = 2", (b'{"type": "note", "n": 2}',))
    result = store.verify()
    assert not result and result.seq == 2


def test_a_removed_interior_event_is_detected(tmp_path: Path) -> None:
    store = _store(tmp_path, 6)
    _raw(tmp_path).execute("DELETE FROM events WHERE seq = 4")
    result = store.verify()
    assert not result and result.seq == 4


def test_swapped_events_are_detected(tmp_path: Path) -> None:
    store = _store(tmp_path, 5)
    db = _raw(tmp_path)
    two, three = db.execute("SELECT prev, body, hash FROM events WHERE seq IN (2, 3) ORDER BY seq").fetchall()
    db.execute("UPDATE events SET prev = ?, body = ?, hash = ? WHERE seq = 2", three)
    db.execute("UPDATE events SET prev = ?, body = ?, hash = ? WHERE seq = 3", two)
    result = store.verify()
    assert not result and result.seq == 2


def test_an_edited_stored_hash_is_detected(tmp_path: Path) -> None:
    store = _store(tmp_path, 3)
    _raw(tmp_path).execute("UPDATE events SET hash = ? WHERE seq = 3", ("0" * 64,))
    result = store.verify()
    assert not result and result.seq == 3


def test_an_edited_stored_link_is_detected(tmp_path: Path) -> None:
    # The hash is computed from the running head, so only the link check sees a changed "prev" column.
    store = _store(tmp_path, 4)
    _raw(tmp_path).execute("UPDATE events SET prev = ? WHERE seq = 3", ("f" * 64,))
    result = store.verify()
    assert not result and result.seq == 3


# ---- what needs an anchor (T2) ------------------------------------------------


def _rewrite_from(tmp_path: Path, store: Store, start: int) -> None:
    """Change event ``start`` and recompute every later hash, as an attacker with file access could."""
    db = _raw(tmp_path)
    events = list(store.events())
    prev = store.genesis if start == 1 else events[start - 2].hash
    for event in events[start - 1 :]:
        body = {**event.body, "n": event.body["n"] + 1000} if event.seq == start else event.body
        digest = event_hash(event.seq, prev, body)
        db.execute(
            "UPDATE events SET prev = ?, body = ?, hash = ? WHERE seq = ?",
            (prev, encode(body), digest, event.seq),
        )
        prev = digest


def test_a_cut_log_is_seen_only_with_an_anchor_at_or_after_the_cut(tmp_path: Path) -> None:
    store = _store(tmp_path, 8)
    at_five, at_head = Anchor(5, list(store.events())[4].hash), store.head()
    _raw(tmp_path).execute("DELETE FROM events WHERE seq > 6")
    assert store.verify()  # the limit, stated in the report: no anchor, no detection
    assert store.verify([at_five])  # the cut is after event 5
    assert not store.verify([at_head])


def test_a_full_rewrite_is_seen_only_up_to_the_newest_anchor(tmp_path: Path) -> None:
    store = _store(tmp_path, 8)
    at_five, at_head = Anchor(5, list(store.events())[4].hash), store.head()
    _rewrite_from(tmp_path, store, 7)
    assert store.verify()  # the limit again
    assert store.verify([at_five])  # the change is after the anchor
    assert not store.verify([at_head])
    _rewrite_from(tmp_path, store, 3)
    assert not store.verify([at_five])  # the change is at or before the anchor


def test_an_anchor_beyond_the_log_or_below_zero_is_refused(tmp_path: Path) -> None:
    store = _store(tmp_path, 2)
    assert not store.verify([Anchor(3, "0" * 64)])
    assert not store.verify([Anchor(-1, store.genesis)])
    assert store.verify([Anchor(0, store.genesis), store.head()])
