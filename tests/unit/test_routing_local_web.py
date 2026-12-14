"""End-to-end study assignment via authenticated web handlers and local HTTP model doubles."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_016_local import OLLAMA, VLLM, Local, call
from test_016_local import local as fake_provider
from test_assistants import _idle
from test_web import HOST, _app, _post

from arf_kernel import checklist, web
from arf_kernel.kernel import Kernel

provider = fake_provider
REVIEW = "review-model:latest"
ROUTING = "/api/routing"
Json = dict[str, Any]


def _configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, server: Local, *, backup: bool = False
) -> tuple[web.App, dict[str, str], str]:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path))
    original = server.answer

    def answer(route: str, data: Json) -> Json:
        response = original(route, data)
        if route == "/api/tags":
            response["models"].append({"name": REVIEW})
        return response

    monkeypatch.setattr(server, "answer", answer)
    app, headers = _app(which=lambda _: None)
    body = json.dumps({"action": "discover", "host": "ollama"}).encode()
    assert app.handle("POST", ROUTING, HOST, body)[0] == 401
    assert not server.calls
    _post(
        app,
        headers,
        "/api/settings",
        {"assistant": "ollama", "model": OLLAMA, "mode": "tools", "port": server.port},
    )
    old = _post(app, headers, "/api/new-study", {"name": "Prior study"})["path"]
    for host in ("ollama", "vllm"):
        listed = _post(app, headers, ROUTING, {"action": "discover", "host": host})
        for item in listed["models"]:
            _post(
                app,
                headers,
                ROUTING,
                {
                    "action": "approve",
                    "host": host,
                    "model": item["model"],
                    "expected": item["expected"],
                    "consent": True,
                },
            )
    current = _post(app, headers, ROUTING, {"action": "view"})
    assert len(current["choices"]) == 3 and current["primary"]["model"] == OLLAMA
    specialist = {"host": "vllm", "model": VLLM}
    plan: Json = {
        "mode": "hybrid",
        "specialist": specialist,
        "verification": {"host": "ollama", "model": REVIEW},
    }
    if backup:
        plan["automation"] = {"fallback": {"primary": specialist}}
    _post(
        app,
        headers,
        ROUTING,
        {"action": "save", "value": plan, "expected": current["expected"], "consent": True},
    )
    assert _post(app, headers, ROUTING, {"action": "view", "path": old})["value"] == {"mode": "single"}
    path = _post(app, headers, "/api/new-study", {"name": "Hybrid example"})["path"]
    assert _post(app, headers, ROUTING, {"action": "view", "path": path})["value"] == plan
    assert not server.turns
    return app, headers, path


def test_local_hybrid_routes_all_three_roles_and_persists_without_reprobing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Local
) -> None:
    app, headers, path = _configured(tmp_path, monkeypatch, provider)
    provider.answers = [
        call("arf_assign_team", role="coding-team", task="Plan a smoke test."),
        "Specialist proposal.",
        {**call("arf_assign_team", role="design-reviewer", task="Critique the test design."), "id": "review"},
        "Reviewer proposal.",
        "Draft proposals collected.",
    ]
    _post(app, headers, "/api/chat/send", {"path": path, "text": "Plan a reproducibility check."})
    chat = _idle(app.chats, path)
    assert "Draft proposals collected." in str(chat["entries"]), chat
    assert (chat["assistant"], chat["model"]) == ("ollama", OLLAMA)
    assert [turn["model"] for turn in provider.turns] == [OLLAMA, VLLM, OLLAMA, REVIEW, OLLAMA]
    reviewer_tools = {tool["function"]["name"] for tool in provider.turns[3]["tools"]}
    assert not reviewer_tools & {"arf_write_file", "arf_assign_team"}
    assert "Specialist proposal." not in str(provider.turns[3])
    assert "Specialist proposal." in str(provider.turns[-1]) and "Reviewer proposal." in str(
        provider.turns[-1]
    )
    before = len(provider.calls)
    reopened, session = _app(which=lambda _: None)
    view = _post(reopened, session, ROUTING, {"action": "view", "path": path})
    assert not view["busy"] and not view["errors"]
    assert [
        (row["role"], row["model"]) for row in reversed(view["history"]) if row["event"] == "reported"
    ] == [("coding-team", VLLM), ("design-reviewer", REVIEW), ("research-lead", OLLAMA)]
    assert reopened.chats.read(path, 0)["entries"] == chat["entries"]
    assert len(provider.calls) == before
    kernel = Kernel.open(Path(path))
    try:
        board = checklist.board(kernel, fresh=True)
        owners = {row["owner"] for row in board["items"] if row["status"] != "verified"}
        assert {"coding-team", "design-reviewer"} <= owners
        assert kernel.store.verify().ok
    finally:
        kernel.store.close()


@pytest.mark.parametrize("status,expected", [(429, [OLLAMA, VLLM]), (403, [OLLAMA])])
def test_local_primary_fallback_obeys_approved_model_and_failure_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Local, status: int, expected: list[str]
) -> None:
    app, headers, path = _configured(tmp_path, monkeypatch, provider, backup=True)

    def selectively_busy(server: Local) -> int:
        route, _, data = server.calls[-1]
        return status if route == "/v1/chat/completions" and data["model"] == OLLAMA else 200

    monkeypatch.setattr(Local, "status", property(selectively_busy), raising=False)
    provider.answers = ["Approved backup response."]
    _post(app, headers, "/api/chat/send", {"path": path, "text": "What is the current status?"})
    chat = _idle(app.chats, path)
    assert [turn["model"] for turn in provider.turns] == expected, chat
    assert ("Approved backup response." in str(chat["entries"])) == (status == 429)
    view = _post(app, headers, ROUTING, {"action": "view", "path": path})
    assert [row["model"] for row in reversed(view["history"]) if row["event"] == "routed"] == expected
    if status == 429:
        assert (chat["assistant"], chat["model"]) == ("vllm", VLLM)
        assert app.chats.assistant_state(path)["selected"]["model"] == OLLAMA
        assert app.chats.assistant_state(path)["last"]["model"] == VLLM


def test_web_claude_alias_keeps_context_and_reports_concrete_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Local
) -> None:
    import sys

    from test_routing_providers import _CLAUDE

    from arf_kernel.routing import claude

    binary = tmp_path / "fake-claude"
    binary.write_text("#!" + sys.executable + "\n" + _CLAUDE)
    binary.chmod(0o700)
    (tmp_path / "mode").write_text("conversation")
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    app, headers = _app(claude=str(binary), which=lambda _: None)
    _post(app, headers, "/api/settings", {"assistant": "claude", "model": "sonnet"})
    for host in ("claude", "ollama"):
        listing = _post(app, headers, ROUTING, {"action": "discover", "host": host})
        (item,) = listing["models"]
        _post(
            app,
            headers,
            ROUTING,
            {
                "action": "approve",
                "host": host,
                "model": item["model"],
                "expected": item["expected"],
                "consent": True,
            },
        )
    form = _post(app, headers, ROUTING, {"action": "view"})
    value = {
        "mode": "hybrid",
        "specialist": {"host": "claude", "model": "sonnet"},
        "verification": {"host": "ollama", "model": OLLAMA},
    }
    _post(
        app,
        headers,
        ROUTING,
        {"action": "save", "value": value, "expected": form["expected"], "consent": True},
    )
    path = _post(app, headers, "/api/new-study", {"name": "Alias case"})["path"]
    for question, answer in [("First question?", "First response token."), ("And then?", "Reused exchange.")]:
        _post(app, headers, "/api/chat/send", {"path": path, "text": question})
        chat = _idle(app.chats, path)
        assert chat["entries"][-1]["text"] == answer, chat["entries"]
        assert (chat["assistant"], chat["model"]) == ("claude", "claude-sonnet-4-6")
        assert app.chats.assistant_state(path)["selected"]["model"] == "sonnet"
    assert not provider.turns
    assert (tmp_path / "sent").read_text().splitlines() == ["sonnet"] + ["claude-sonnet-4-6"] * 3
