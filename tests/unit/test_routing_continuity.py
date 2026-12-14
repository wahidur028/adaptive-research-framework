"""Study transfers must track routing and recoverable workers without leaking their data."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_assistants import FAKES, LAUNCHER
from test_web import _app, _post, _study

from arf_kernel import continuity, memory
from arf_kernel.kernel import Kernel, KernelError
from arf_kernel.routing.continuity import Checkpoints
from arf_kernel.routing.models import Target
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.state import RoutingStore


def _grant(name: str) -> Grant:
    return Grant(Target("ollama", "private-" + name), "private-endpoint", "private-alias-" + name, True)


def _configure(k: Kernel, expected: int = 0, *, hybrid: bool = True) -> RoutingStore:
    store = RoutingStore(memory.local(k, "routing/settings.db"))
    lead, specialist, verifier = _grant("lead"), _grant("specialist"), _grant("verifier")
    catalog = Catalog((lead, specialist, verifier))
    value = (
        {
            "mode": "hybrid",
            "specialist": specialist.target.as_dict(),
            "verification": verifier.target.as_dict(),
        }
        if hybrid
        else {"mode": "single"}
    )
    preview = store.preview(value, expected=expected, primary=lead.target, catalog=catalog, context="turn")
    store.confirm(preview["nonce"], consent=True, primary=lead.target, catalog=catalog, context="turn")
    return store


def test_legacy_and_unconfirmed_routing_are_invisible_to_handoff(tmp_path: Path) -> None:
    k = _study(tmp_path)
    head = k.store.head()
    original = continuity.snapshot(k, write=False)
    assert "routing" not in original and "routing_problem" not in original
    assert not memory.local(k, "routing").exists()
    settings = RoutingStore(memory.local(k, "routing/settings.db"))
    preview = settings.preview(
        {"mode": "single"}, expected=0, primary=None, catalog=Catalog([]), context=original["digest"]
    )
    assert not Checkpoints(memory.local(k, "routing/checkpoints.db")).pending()
    fresh = continuity.snapshot(k, write=False)
    assert original["digest"] == fresh["digest"] and "routing" not in fresh
    settings.confirm(
        preview["nonce"], consent=False, primary=None, catalog=Catalog([]), context=fresh["digest"]
    )
    assert continuity.snapshot(k, write=False)["digest"] != original["digest"]
    assert k.store.head() == head


def test_routing_summary_is_study_scoped_and_verifies_every_change(tmp_path: Path) -> None:
    k = _study(tmp_path)
    store = _configure(k)
    current = continuity.snapshot(k)
    assert current["routing"]["mode"] == "hybrid" and current["routing"]["revision"] == 1
    assert "private-" not in json.dumps(current)
    assert current["routing"]["fingerprint"] in current["text"]
    assert "Execution · hybrid" in memory.local(k, "handoff.md").read_text()
    assert not memory.local(k, "routing/checkpoints.db").exists()
    # An in-flight settings writer must never cause a second writer lock under the ledger lock.
    with store._db() as db:
        db.execute("UPDATE config SET rev=2")
        assert continuity.snapshot(k, write=False)["digest"] == current["digest"]
        db.execute("UPDATE config SET rev=1")
    _configure(k, 1, hybrid=False)
    single = continuity.snapshot(k)
    assert single["routing"]["mode"] == "single" and single["routing"]["revision"] == 2
    assert single["routing"]["fingerprint"] != current["routing"]["fingerprint"]
    _configure(k, 2)
    again = continuity.snapshot(k)
    assert again["routing"]["fingerprint"] == current["routing"]["fingerprint"]
    assert len({current["digest"], single["digest"], again["digest"]}) == 3
    other = tmp_path / "other"
    other.mkdir()
    assert "routing" not in continuity.snapshot(_study(other))


def test_worker_digest_includes_truncated_ids_and_hidden_changes(tmp_path: Path) -> None:
    k = _study(tmp_path)
    worker = Checkpoints(memory.local(k, "routing/checkpoints.db"))
    grant = _grant("specialist")
    ids = tuple(f"T{i:03}" for i in range(25))
    cp = worker.begin("coding-team", ids, grant, "private-snapshot")
    start = continuity.snapshot(k)
    assert start["routing"]["pending"] == 1 and start["routing"]["unconfirmed"] == 0
    assert start["routing"]["ids"] == list(ids[:20]) and start["routing"]["total_ids"] == len(ids)
    assert "Pending worker handoffs · 1" in start["text"]
    assert "T001" in start["text"] and "T024" not in start["text"]
    worker.before(cp, "arf_write_file", "private-snapshot")
    issuing = continuity.snapshot(k)
    assert issuing["routing"]["unconfirmed"] == 1
    worker.after(cp, "private-new", evidence=("E98765",))
    acknowledged = continuity.snapshot(k)
    assert acknowledged["routing"] == start["routing"]
    assert "private-" not in json.dumps(acknowledged)
    assert "E98765" not in json.dumps(acknowledged)
    worker.finish(cp, "private-new", ok=False)
    interrupted = continuity.snapshot(k)
    assert len({v["digest"] for v in (start, issuing, acknowledged, interrupted)}) == 4
    cp = worker.begin("coding-team", ids, grant, "private-new")
    worker.finish(cp, "private-new", ok=True)
    assert not continuity.snapshot(k)["routing"]["pending"]
    assert not memory.local(k, "routing/settings.db").exists()


def test_assistant_revision_identifies_missing_settings_pair(tmp_path: Path) -> None:
    k = _study(tmp_path)
    store = _configure(k)
    continuity.save(k, {"routing_revision": 1})
    assert continuity.snapshot(k)["routing"]["revision"] == 1
    store.path.unlink()
    store.marker.unlink()
    with pytest.raises(KernelError, match="routing"):
        continuity.require_routing(continuity.snapshot(k))
    assert not store.path.exists()
    _configure(k, hybrid=False)
    continuity.require_routing(continuity.snapshot(k))


@pytest.mark.parametrize("damage", ["settings", "worker", "identity", "missing", "scope", "choice"])
def test_broken_routing_is_visible_and_blocks_transfers(tmp_path: Path, damage: str) -> None:
    k = _study(tmp_path)
    store = _configure(k)
    checkpoints = Checkpoints(memory.local(k, "routing/checkpoints.db"))
    checkpoints.begin("coding-team", ("T1",), _grant("specialist"), "private-snapshot")
    if damage == "settings":
        store.path.write_bytes(b"private-damaged")
    elif damage == "worker":
        with closing(sqlite3.connect(checkpoints.path)) as db, db:
            db.execute("DELETE FROM frames")
    elif damage == "identity":
        checkpoints.marker.write_text("0" * 64)
    elif damage == "missing":
        store.path.unlink()
    elif damage == "scope":
        with store._db() as db:
            db.execute("UPDATE config SET scope='global'")
    else:
        with store._db() as db:
            db.execute("UPDATE config SET choice=?", (json.dumps({"mode": "private-invalid"}),))
    for strict in (False, True):
        view = continuity.snapshot(k, strict=strict)
        assert view["routing_problem"] in view["issues"] and view["routing_problem"] in view["text"]
        assert "private-" not in json.dumps(view)
        with pytest.raises(KernelError, match="routing"):
            continuity.require_routing(view)
    if damage == "missing":
        assert not store.path.exists()


@pytest.mark.parametrize("resume", [False, True])
def test_old_assistant_preview_expires_after_routing_settings_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, resume: bool
) -> None:
    k = _study(tmp_path)
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
    app, headers = _app(**{name: str(FAKES / name) for name in ("claude", "codex")})
    req = {"path": str(tmp_path), "host": "codex", "model": "codex-test-two", "resume": resume}
    plan = _post(app, headers, "/api/assistant", req)
    _configure(k, hybrid=False)
    _post(app, headers, "/api/assistant", {"nonce": plan["nonce"]}, expect=400)
    memory.local(k, "routing/checkpoints.db").write_bytes(b"damaged")
    _post(app, headers, "/api/assistant", req, expect=400)
    assert not continuity.route(k) and not app.chats.read(str(tmp_path), 0)["entries"]
