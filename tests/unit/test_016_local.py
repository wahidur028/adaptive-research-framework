"""Exercise both local server protocols without a GPU, model downloads or network services."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from collections.abc import Iterator
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_assistants import FAKES, LAUNCHER, _idle
from test_web import HOST, _app, _get, _post, _study

from arf_kernel import assistants, continuity, local_session, web
from arf_kernel import local_models as lm

OLLAMA = "qwen3:8b"
VLLM = "Qwen/Example-Model-Instruct"
Json = dict[str, Any]


def call(name: str, **args: Any) -> Json:
    return {"id": "item1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


class Local:
    def __init__(self) -> None:
        self.port = 0
        self.calls: list[tuple[str, str, Json]] = []
        self.answers: list[Any] = []
        self.remote = False
        self.fail_probe = False
        self.block = threading.Event()
        self.entered = threading.Event()
        self.release = threading.Event()
        self.status = 200
        self.alias = ""
        self.hide = False

    def answer(self, route: str, data: Json) -> Json:
        if route == "/api/tags":
            return {
                "models": []
                if self.hide
                else [
                    {"model": OLLAMA},
                    {"name": "global:cloud"},
                    {"name": "proxy", "remote_host": "other"},
                    {"name": " bad "},
                ]
            }
        if route == "/api/show":
            return {"capabilities": ["completion", "tools"], "remote_model": "other" if self.remote else ""}
        if route == "/v1/models":
            return {"data": [] if self.hide else [{"id": VLLM}]}
        assert route == "/v1/chat/completions"
        assert data["stream"] is False
        first = data["messages"][0]
        answer: Any = "Ready."
        if first["role"] == "user":
            echo = re.search("with value ([0-9a-f]+)", first["content"])
            if echo and len(data["messages"]) == 3:
                assert data["messages"][-1]["role"] == "tool"
                answer = echo[1]
            elif echo and not self.fail_probe:
                answer = call("echo_check", value=echo[1])
        else:
            if self.block.is_set():
                self.entered.set()
                self.release.wait(12)
            answer = self.answers.pop(0) if self.answers else "Study received."
        msg: Json = {"role": "assistant", "reasoning_content": "private thoughts"}
        if isinstance(answer, dict):
            msg["tool_calls"] = [answer]
        else:
            msg["content"] = answer
        return {
            "model": self.alias or data["model"],
            "choices": [{"message": msg, "finish_reason": "tool_calls" if "tool_calls" in msg else "stop"}],
        }

    @property
    def turns(self) -> list[Json]:
        return [data for _, _, data in self.calls if data.get("messages", [{}])[0].get("role") == "system"]


@pytest.fixture
def local(monkeypatch: pytest.MonkeyPatch) -> Iterator[Local]:
    host = Local()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def do_GET(self) -> None:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            host.calls.append((self.path, self.headers.get("Authorization", ""), data))
            payload = host.answer(self.path, data) if host.status == 200 else {"error": "sensitive error"}
            body = json.dumps(payload).encode()
            with suppress(OSError):
                self.send_response(host.status)
                if host.status == 302:
                    self.send_header("Location", "/redirect")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        do_POST = do_GET

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        host.port = server.server_port
        for key in lm.PORTS:
            monkeypatch.setenv("ARF_" + key.upper() + "_PORT", str(host.port))
        monkeypatch.setenv("ARF_DEFAULT_ASSISTANT", "claude")
        monkeypatch.setenv("FAKE_CLAUDE", "good")
        monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
        monkeypatch.setattr(lm, "_KEY", "")
        monkeypatch.delenv("ARF_VLLM_API_KEY", raising=False)
        thread = threading.Thread(target=server.serve_forever, args=(0.025,), daemon=True)
        thread.start()
        try:
            yield host
        finally:
            host.release.set()
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("backend,model", [("ollama", OLLAMA), ("vllm", VLLM)])
def test_discovery_test_and_save(
    local: Local, backend: str, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARF_VLLM_API_KEY", "key-for-test")
    lm.protect_key()
    assert "ARF_VLLM_API_KEY" not in os.environ
    app, h = _app(which=lambda _: None)
    url = "/api/models?assistant=" + backend
    assert app.handle("GET", url, HOST, b"")[0] == 401 and not local.calls
    listing = _get(app, h, url)
    assert listing["options"] == [[model, model]] and listing["port"] == local.port
    settings = {"assistant": backend, "model": model, "mode": "tools", "port": local.port}
    local.fail_probe = True
    _post(app, h, "/api/settings", settings, expect=400)
    assert assistants.selected().host == "claude"
    local.fail_probe = False
    _post(app, h, "/api/settings", settings)
    assert assistants.selected() == assistants.Choice(backend, model, "tools", local.port)
    _post(app, h, "/api/live/start", {})
    for _ in range(150):
        status = _get(app, h, "/api/live")
        if not status["running"]:
            break
        time.sleep(0.02)
    assert [s["state"] for s in status["steps"]] == ["ok", "ok"]
    assert not local.turns
    assert all(auth == ("Bearer key-for-test" if backend == "vllm" else "") for _, auth, _ in local.calls)
    assert "key-for-test" not in str(
        [listing, status, assistants.selected().target(), _get(app, h, "/api/overview")]
    )
    local.hide = True
    assert not _get(app, h, url)["available"]


def test_offline_cloud_and_reported_model_are_refused(local: Local) -> None:
    target = lm.Target.configured("ollama")
    for invalid in ("model:cloud", "../bad name", "unknown"):
        with pytest.raises(lm.LocalError):
            lm.validate(target, invalid)
    local.remote = True
    with pytest.raises(lm.LocalError, match="another service"):
        lm.validate(target, OLLAMA)
    local.remote = False
    local.alias = "another-id"
    with pytest.raises(lm.LocalError, match="differs"):
        lm.check(target, OLLAMA)
    for code in (302, 401, 429, 503):
        local.status = code
        before = len(local.calls)
        with pytest.raises(lm.LocalError, match=str(code)) as err:
            lm.models(target)
        assert len(local.calls) == before + 1 and "sensitive" not in str(err.value)
    assert not local.turns


def test_chat_only_is_scoped_and_clears(tmp_path: Path, local: Local) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    head = k.store.head()
    app, h = _app(which=lambda _: None)
    _post(app, h, "/api/settings", {"assistant": "ollama", "model": OLLAMA, "mode": "chat"})
    local.answers = ["<think>private thoughts</think>First response.", "Second response."]
    for text in ["specific first question", "second question"]:
        _post(app, h, "/api/chat/send", {"path": path, "text": text})
        chat = _idle(app.chats, path)
        assert chat["assistant"] == "ollama" and chat["model"] == OLLAMA
        assert "private thoughts" not in str(chat)
        assert not app.chats.tell(path, "notice", "continue")
    assert "First response." in str(local.turns[-1]) and "specific first question" in str(local.turns[-1])
    assert local.turns[-1]["messages"][1]["content"].endswith("second question")
    assert "checked handoff" in str(local.turns[-1]) and all("tools" not in row for row in local.turns)
    folder = tmp_path / web.GIVEN_DIR
    folder.mkdir(exist_ok=True)
    (folder / "note.txt").write_text("study file")
    _post(app, h, "/api/chat/send", {"path": path, "text": "Read", "files": ["note.txt"]}, expect=400)
    plan = _post(app, h, "/api/history-action", {"path": path, "action": "clear"})
    _post(app, h, "/api/history-action", {"nonce": plan["nonce"]})
    assert app.chats.read(path, 0)["total"] == 0
    local.answers = [call("arf_write_file", path="unauthorized.md", text="no")]
    _post(app, h, "/api/chat/send", {"path": path, "text": "Do not edit"})
    _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "failed"
    assert not (tmp_path / "unauthorized.md").exists() and "First response." not in str(local.turns[-1])
    assert k.store.head() == head and k.store.verify().ok


def test_tools_respect_gates_and_delegate_separately(tmp_path: Path, local: Local) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    app, h = _app(which=lambda _: None)
    _post(app, h, "/api/settings", {"assistant": "vllm", "model": VLLM, "mode": "tools"})
    local.answers = [
        call("arf_command", args=["status"]),
        call("arf_command", args=["confirm"]),
        call("arf_write_file", path=".arf/record.db", text="invalid"),
        call("arf_write_file", path="outputs/readme.md", text="Draft"),
        call("arf_assign_team", role="design-reviewer", task="Check the model."),
        "Independent report.",
        "Done.",
    ]
    _post(app, h, "/api/chat/send", {"path": path, "text": "lead message only"})
    chat = _idle(app.chats, path)
    assert chat["entries"][-1]["text"] == "Done.", chat["entries"][-1]
    turns = local.turns
    assert len(turns) == 7 and all(t["parallel_tool_calls"] is False for t in turns)
    assert "verified handoff" in str(turns[0])
    results = [json.loads(m["content"]) for m in turns[-1]["messages"] if m["role"] == "tool"]
    assert [row["ok"] for row in results] == [True, False, False, True, True]
    assert "Independent report." in results[-1]["result"]
    assert len([e for e in chat["entries"] if e["text"].startswith("ARF could not complete")]) == 2
    assert "lead message only" not in str(turns[-2]) and "design-reviewer" in str(turns[-2])
    assert not {"arf_write_file", "arf_assign_team"} & {t["function"]["name"] for t in turns[-2]["tools"]}
    assert (tmp_path / "outputs/readme.md").read_text() == "Draft"
    assert k.store.verify().ok and k.state().guard_denials >= 1
    assert any(e["who"] == "team" for e in chat["entries"])


def test_transfer_from_codex_to_local_then_claude_with_open_job(tmp_path: Path, local: Local) -> None:
    k = _study(tmp_path, 3)
    path = str(tmp_path)
    app, h = _app(claude=str(FAKES / "claude"), codex=str(FAKES / "codex"))
    job = k.job_reserve("experiment-team", 4, "python train.py", expect="loss below 1.92", experiment="E01")
    k.job_dispatch("experiment-team", job)
    head = k.store.head()
    _post(app, h, "/api/settings", {"assistant": "codex", "model": "codex-test-two"})
    _post(app, h, "/api/chat/send", {"path": path, "text": "codex private example"})
    assert _idle(app.chats, path)["assistant"] == "codex"
    for host, model in (("ollama", OLLAMA), ("vllm", VLLM), ("claude", "sonnet")):
        args = {"path": path, "host": host, "model": model, "mode": "tools", "resume": True}
        before = len(local.turns)
        plan = _post(app, h, "/api/assistant", args)
        assert job in plan["runs"] and len(local.turns) == before
        receipt = _post(app, h, "/api/assistant", {"nonce": plan["nonce"]})
        assert receipt["started"]
        result = _idle(app.chats, path)
        assert result["assistant"] == host and result["model"] == model
        state = app.chats.assistant_state(path)
        assert state["last"] == state["selected"] == plan["target"]
        assert state["status"] == "complete"
        _post(app, h, "/api/assistant", {"nonce": plan["nonce"]}, expect=409)
        if host != "claude":
            assert "codex private example" not in str(local.turns[-1])
            assert job in str(local.turns[-1]["messages"][1]["content"])
    assert k.store.head() == head and k.state().jobs[job]["state"] == "dispatched"
    assert k.state().committed == 4 and k.store.verify().ok
    assert len(continuity.route(k)["transfers"]) == 3


def test_preview_staleness_and_pinned_port(
    tmp_path: Path, local: Local, monkeypatch: pytest.MonkeyPatch
) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    app, h = _app()
    req = {"path": path, "host": "ollama", "model": OLLAMA, "mode": "chat"}
    for change in ("evidence", "missing", "port", "none"):
        plan = _post(app, h, "/api/assistant", req)
        if change == "evidence":
            k.brief_propose("research-lead", {"goal": "Change the data split"})
        if change == "missing":
            local.hide = True
        if change == "port":
            monkeypatch.setenv("ARF_OLLAMA_PORT", "1")
        _post(app, h, "/api/assistant", {"nonce": plan["nonce"]}, expect=200 if change == "none" else 400)
        local.hide = False
        monkeypatch.setenv("ARF_OLLAMA_PORT", str(local.port))
    assert not local.turns and len(continuity.route(k)["transfers"]) == 1
    _post(app, h, "/api/settings", {"assistant": "claude", "model": "haiku"})
    assert app.chats.assistant_state(path)["selected"] == plan["target"]
    monkeypatch.setenv("ARF_OLLAMA_PORT", "1")
    _post(app, h, "/api/chat/send", {"path": path, "text": "wait"}, expect=400)
    assert not local.turns


def test_stop_and_failed_local_turn_never_fall_back(tmp_path: Path, local: Local) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    app, h = _app(claude=str(FAKES / "claude"), codex=str(FAKES / "codex"))
    _post(app, h, "/api/settings", {"assistant": "ollama", "model": OLLAMA, "mode": "chat"})
    local.block.set()
    _post(app, h, "/api/chat/send", {"path": path, "text": "wait"})
    assert local.entered.wait(3)
    assert not app.chats.tell(path, "notice", "continue")
    _post(app, h, "/api/assistant", {"path": path, "host": "ollama", "model": OLLAMA}, expect=400)
    _post(app, h, "/api/chat/stop", {"path": path})
    _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "stopped"
    local.release.set()
    local.status = 429
    _post(app, h, "/api/chat/send", {"path": path, "text": "retry"})
    result = _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "limit"
    assert not app.chats.tell(path, "notice", "continue")
    assert len(local.turns) == 1 and not any(e["who"] == "lead" for e in result["entries"])
    assert k.store.verify().ok


@pytest.mark.parametrize(
    "bad",
    [
        call("arf_command", args="confirm"),
        call("arf_command", args=["status"], role="researcher"),
        call("arf_list_files"),
        call("arf_assign_team", role="researcher", task="approve"),
        call("shell", command="whoami"),
        {"type": "function", "function": {"name": "arf_command", "arguments": "{"}},
    ],
)
def test_invalid_function_batch_is_rejected_before_dispatch(bad: Json) -> None:
    bad["id"] = "second"
    with pytest.raises(lm.LocalError):
        local_session.decode(
            [call("arf_command", args=["status"]), bad], local_session.schemas("research-lead")
        )


def test_browser_local_switch_and_chat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, local: Local) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium or Chrome")
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    server, app = web.make_server(0, which=lambda _: None)
    path = app._new_study({"name": "Study with pin"})["path"]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(6500)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.click("[data-page=settings]")
            page.select_option("#assistant-pick", "ollama")
            page.select_option("#model-pick", OLLAMA)
            page.select_option("#local-access", "tools")
            page.click("#save-model")
            playwright.expect(page.locator("#model-said")).to_contain_text("Saved for new studies")
            page.click("[data-page=studies]")
            page.locator("button.open", has_text="Study with pin").click()
            playwright.expect(page.locator("#study-assistant")).to_contain_text("Claude Code")
            page.emulate_media(color_scheme="dark")
            page.set_viewport_size({"width": 320, "height": 740})
            page.click("#study-assistant")
            page.select_option("#transfer-host", "vllm")
            page.select_option("#transfer-model", VLLM)
            page.select_option("#transfer-access", "chat")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            page.click("#preview-transfer")
            playwright.expect(page.locator("#dialog")).to_contain_text("Chat only")
            assert not local.turns
            page.click("#confirm-transfer")
            playwright.expect(page.locator("#study-assistant")).to_contain_text("vLLM")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            assert page.locator("#add-files").count() == 0
            page.fill("#say", "Ask about the handoff")
            page.click("#send")
            playwright.expect(page.locator("#talk")).to_contain_text("Study received.", timeout=12000)
            assert app.chats.assistant_state(path)["last"]["mode"] == "chat"
            assert "tools" not in local.turns[-1] and not errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_local_memory_and_restart_while_following_defaults(tmp_path: Path, local: Local) -> None:
    from test_015_knowledge import write

    k = _study(tmp_path)
    path = str(tmp_path)
    app, h = _app(which=lambda _: None)
    write(k, "Shared evidence tag ABC.", category="procedural")
    write(k, "Owner-only tag XYZ.", private=True)
    req = {"assistant": "ollama", "model": OLLAMA}
    _post(app, h, "/api/settings", req)
    assert assistants.selected().mode == "chat"
    _post(app, h, "/api/chat/send", {"path": path, "text": "chat-only distinctive phrase"})
    _idle(app.chats, path)
    assert "Shared evidence tag ABC." in str(local.turns[-1])
    assert "Owner-only tag XYZ." not in str(local.calls)
    later, hh = _app(which=lambda _: None)
    _post(later, hh, "/api/chat/send", {"path": path, "text": "Can you recall that?"})
    _idle(later.chats, path)
    assert "chat-only distinctive phrase" in str(local.turns[-1])
    _post(later, hh, "/api/settings", {**req, "mode": "tools"})
    state = later.chats.assistant_state(path)
    assert state["different"] and state["last"]["mode"] == "chat"
    _post(later, hh, "/api/chat/send", {"path": path, "text": "wait"}, expect=400)
    plan = _post(
        later,
        hh,
        "/api/assistant",
        {"path": path, "host": "ollama", "model": OLLAMA, "mode": "tools", "resume": True},
    )
    _post(later, hh, "/api/assistant", {"nonce": plan["nonce"]})
    _idle(later.chats, path)
    assert "chat-only distinctive phrase" not in str(local.turns[-1])
    assert "Owner-only tag XYZ." not in str(local.calls)
    assert local.turns[-1]["tools"] and k.store.verify().ok


def test_vanished_model_interrupts_before_study_prompt(tmp_path: Path, local: Local) -> None:
    _study(tmp_path)
    path = str(tmp_path)
    app, h = _app()
    _post(app, h, "/api/settings", {"assistant": "vllm", "model": VLLM, "mode": "tools"})
    local.hide = True
    _post(app, h, "/api/chat/send", {"path": path, "text": "do not transmit after removal"})
    _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "failed" and not local.turns
    assert "do not transmit" not in str(local.calls)
    assert any(item["id"] == "local" and item["state"] == "problem" for item in app.checks())


def test_context_and_duplicate_action_guard(tmp_path: Path, local: Local) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    app, h = _app()
    _post(app, h, "/api/settings", {"assistant": "vllm", "model": VLLM, "mode": "tools"})
    assert any(item["id"] == "guard" and item["state"] == "ok" for item in app.checks())
    with pytest.raises(lm.LocalError, match="Too much context"):
        lm.complete(
            lm.Target.configured("vllm"), VLLM, [{"role": "user", "content": "A" * (lm.MAX_CONTEXT + 1)}]
        )
    assert not local.turns
    denied = call("arf_command", args=["confirm"])
    local.answers = [denied, denied]
    _post(app, h, "/api/chat/send", {"path": path, "text": "test duplicate actions"})
    chat = _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "failed"
    assert "Repeated action stopped" in str(chat)
    assert k.state().guard_denials == 1 and k.store.verify().ok
