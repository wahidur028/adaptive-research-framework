"""Linux first use must remain inert until an explicit choice is saved."""

from __future__ import annotations

import json
import shutil
import sys
import threading
from pathlib import Path

import pytest
from test_assistants import FAKES
from test_easy import _install
from test_web import _app, _get, _post, _study

from arf_kernel import assistants, home, web


@pytest.fixture(autouse=True)
def first_use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARF_DEFAULT_ASSISTANT", raising=False)
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux installer")
@pytest.mark.parametrize("claude_present", [False, True])
def test_installer_never_writes_a_default(tmp_path: Path, claude_present: bool) -> None:
    result, folder, _ = _install(tmp_path, "--no-page", with_claude=claude_present)
    assert result.returncode == 0
    launcher = (folder / ".local/bin/arf").read_text()
    assert "ARF_DEFAULT_ASSISTANT" not in launcher and "claude" not in launcher and "codex" not in launcher
    config = folder / ".adaptive-research-framework/settings.json"
    saved = json.loads(config.read_text()) if config.is_file() else {}
    assert not {"assistant", "model", "codex_model", "ollama_model", "vllm_model"} & saved.keys()


def test_no_fallback_for_initial_invalid_or_unconfigured_studies(tmp_path: Path) -> None:
    _study(tmp_path)
    touched: list[str] = []

    def discover(name: str) -> None:
        touched.append(name)

    app, h = _app(which=discover)
    path = str(tmp_path)
    for initial in (None, "removed-backend"):
        if initial:
            home.set_setting("assistant", initial)
        view = _get(app, h, "/api/overview")
        assert view["assistant"] == view["model"] == "" and view["model_options"] == []
        assert not _get(app, h, "/api/live")["assistant"]
        assert not _get(app, h, "/api/study?path=" + path)["assistant_state"]["selected"]["host"]
        assert app.checks()[-1]["id"] == "assistant"
        _post(app, h, "/api/live/start", {}, expect=400)
        _post(app, h, "/api/new-study", {"name": "Not yet"}, expect=400)
        _post(app, h, "/api/settings", {"model": "haiku"}, expect=400)
        _post(app, h, "/api/settings", {"assistant": "codex"}, expect=400)
        _post(app, h, "/api/chat/send", {"path": path, "text": "wait"}, expect=400)
        assert not app.chats.tell(path, "waiting", "do not start")
        assert not app.chats.read(path, 0)["total"] and not home.studies().exists()
    assert not touched


def test_study_pin_survives_without_global_default(tmp_path: Path) -> None:
    app, h = _app(claude=str(FAKES / "claude"))
    _post(app, h, "/api/settings", {"assistant": "claude", "model": "sonnet"})
    path = app._new_study({"name": "Keep this assignment"})["path"]
    home.set_setting("assistant", "")
    assert not assistants.selected().host
    state = app.chats.assistant_state(path)
    assert state["pinned"] and state["selected"] == {"host": "claude", "model": "sonnet"}
    assert state["default"] == {"host": "", "model": ""}


def test_first_visit_settings_waits_for_both_explicit_choices(monkeypatch: pytest.MonkeyPatch) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium or Chrome")
    requests: list[str] = []

    def catalog(self: assistants.Catalogs, assistant: str, refresh: bool = False) -> dict[str, object]:
        requests.append(assistant)
        return {
            "assistant": assistant,
            "available": True,
            "live": True,
            "model": "",
            "options": [["", "Use the Codex default"], ["chosen-id", "Chosen model"]],
            "issue": "",
        }

    monkeypatch.setattr(assistants.Catalogs, "get", catalog)
    server, app = web.make_server(0, which=lambda _: None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 375, "height": 820})
            page.set_default_timeout(7000)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.wait_for_selector("#assistant-pick")
            assert not page.input_value("#assistant-pick") and not page.input_value("#model-pick")
            assert page.is_disabled("#save-model") and page.is_disabled("#refresh-models")
            assert page.locator("#main .card").first.get_attribute("id") == "model-card"
            assert not requests and not home.setting("assistant")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            page.click("[data-page=setup]")
            page.click("#choose-assistant")
            page.wait_for_selector("#assistant-pick")
            assert not requests
            page.select_option("#assistant-pick", "codex")
            playwright.expect(page.locator("#model-pick")).to_have_value("--choose")
            assert requests == ["codex"] and page.is_disabled("#save-model")
            page.select_option("#model-pick", "chosen-id")
            assert not home.setting("assistant")
            page.click("#save-model")
            page.click("#setup-home")
            page.wait_for_selector("#new-name")
            assert assistants.selected() == assistants.Choice("codex", "chosen-id")
            page.reload()
            page.wait_for_selector("#new-name")
            assert not errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux installer")
def test_unconfigured_linux_install_can_continue_if_optional_plugin_fails(tmp_path: Path) -> None:
    tool = tmp_path / "tools/claude"
    tool.parent.mkdir()
    tool.write_text("#!/bin/sh\nexit 1\n")
    tool.chmod(0o755)
    result, folder, _ = _install(tmp_path, "--no-page", with_claude=False)
    assert result.returncode == 0 and "needs its plugin" in result.stdout
    assert (folder / ".local/bin/arf").is_file()
    before = (folder / ".adaptive-research-framework/app/install.sh").read_bytes()
    again, _, _ = _install(tmp_path, "--no-page", with_claude=False)
    assert again.returncode == 1 and "Restored the previous framework files" in again.stdout
    assert (folder / ".adaptive-research-framework/app/install.sh").read_bytes() == before
