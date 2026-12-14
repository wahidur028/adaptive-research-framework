"""Browser contract for changing routing on established studies and recovering holds."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_016_local import OLLAMA, VLLM, Local
from test_016_local import local as fake_provider
from test_assistants import _idle
from test_routing_local_web import ROUTING, _configured
from test_web import _post

from arf_kernel import assistants, continuity, routing_service
from arf_kernel.routing.continuity import Checkpoints
from arf_kernel.routing.limits import Limits
from arf_kernel.routing.models import LEAD, Target

provider = fake_provider


def test_switch_preserves_primary_and_drafts_are_bound_to_a_routing_revision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    provider: Local,
) -> None:
    app, headers, path = _configured(tmp_path, monkeypatch, provider)
    study = {"path": path}
    before = app.chats.assistant_state(path)
    old = {**before["selected"], "revision": before["revision"]}
    provider.answers = ["A recorded Hybrid answer."]
    _post(app, headers, "/api/chat/send", {**study, "text": "What is pending?", "expected": old})
    first = _idle(app.chats, path)
    form = _post(app, headers, ROUTING, {**study, "action": "view"})
    action = {**study, "action": "save", "value": {"mode": "single"}, "expected": form["expected"]}
    lock = continuity.claim(path)
    try:
        assert lock.is_locked
        _post(app, headers, ROUTING, action, expect=400)
    finally:
        lock.release()
    saved = _post(app, headers, ROUTING, action)
    assert saved["value"] == {"mode": "single"}
    _post(app, headers, ROUTING, action, expect=409)
    _post(app, headers, "/api/chat/send", {**study, "text": "Stale draft", "expected": old}, expect=400)
    assert app.chats.read(path, 0) == first
    assert len(provider.turns) == 1
    current = app.chats.assistant_state(path)
    assert current["selected"] == before["selected"] and current["revision"] > before["revision"]
    assert saved["selection_revision"] == current["revision"]
    provider.answers = ["An ordinary Single model answer."]
    _post(
        app,
        headers,
        "/api/chat/send",
        {**study, "text": "What changed?", "expected": {**old, "revision": current["revision"]}},
    )
    second = _idle(app.chats, path)
    assert "An ordinary Single model answer." in str(second)
    assert "A recorded Hybrid answer." in str(second)
    assert _post(app, headers, ROUTING, {"action": "view"})["value"]["mode"] == "hybrid"


def test_revoke_blocks_dispatch_and_cannot_change_primary_behind_a_saved_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    provider: Local,
) -> None:
    app, headers, path = _configured(tmp_path, monkeypatch, provider)
    _post(
        app,
        headers,
        "/api/settings",
        {"assistant": "vllm", "model": VLLM, "mode": "tools", "port": provider.port},
        expect=409,
    )
    assert assistants.selected().model == OLLAMA
    form = _post(app, headers, ROUTING, {"action": "view"})
    remove = {"action": "revoke", "host": "vllm", "model": VLLM, "expected": form["expected"]}
    _post(app, headers, ROUTING, remove, expect=409)
    _post(app, headers, ROUTING, {**remove, "confirmed": True})
    _post(app, headers, "/api/chat/send", {"path": path, "text": "What is the next step?"}, expect=409)
    assert not provider.turns
    assert not app.chats.read(path, 0)["entries"]
    assert _post(app, headers, ROUTING, {"action": "view", "path": path})["errors"]


def test_interrupted_worker_must_be_reconciled_on_exact_record_before_mode_change(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    provider: Local,
) -> None:
    app, headers, path = _configured(tmp_path, monkeypatch, provider)

    def request(action: str = "view", expect: int = 200, **fields: Any) -> dict[str, Any]:
        result: dict[str, Any] = _post(
            app, headers, ROUTING, {"path": path, "action": action, **fields}, expect=expect
        )
        return result

    before = request()
    with continuity.closing_kernel(path) as k:
        source = routing_service.store(k)
        grant = app.providers.catalog().require(Target("ollama", OLLAMA))
        tickets = Limits(source.path.with_name("limits.db"))
        cp = Checkpoints(source.path.with_name("checkpoints.db"))
        tickets.begin(LEAD, grant, {})
        worker = cp.begin(LEAD, (), grant, "old")
        cp.before(worker, "arf_write_file", "old")
        cp.finish(worker, "old", ok=False)
    request("reconcile", 409, expected=before["expected"], confirmed=True)
    now = request()
    request("save", 409, expected=now["expected"], value={"mode": "single"})
    request("reconcile", 409, expected=now["expected"], confirmed=False)
    assert now["usage"]["active"] == 1 and now["pending"][0]["status"] == "uncertain"
    fixed = request("reconcile", expected=now["expected"], confirmed=True)
    assert fixed["usage"]["interrupted"] == 1 and fixed["usage"]["active"] == 0
    assert fixed["pending"][0]["status"] == "reconciled"
    assert request("save", expected=fixed["expected"], value={"mode": "single"})["value"]["mode"] == "single"
    assert not provider.turns
