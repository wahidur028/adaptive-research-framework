"""Optional real-browser acceptance path, using the existing offline host fixtures."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

import pytest
from test_assistants import FAKES, LAUNCHER
from test_web import _study

from arf_kernel import web


def test_handoff_memory_and_draft_in_light_and_dark(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium or Chrome")
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
    k = _study(tmp_path)
    before = k.store.head()
    server, app = web.make_server(
        0, which=lambda _: None, claude=str(FAKES / "claude"), codex=str(FAKES / "codex")
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme="light")
            page.set_default_timeout(15000)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.locator("[data-page=studies]").click()
            page.locator("button.open", has_text="demo").first.click()
            page.fill("#say", "Unsent draft")
            page.click("#study-memory")
            page.click("#new-note")
            page.select_option("#note-category", "negative")
            page.fill("#note-text", "Smaller windows dropped recall. <strong>Untrusted</strong>")
            page.fill("#note-evidence", "Results, table 5")
            page.click("#save-note")
            page.get_by_role("button", name="Verify", exact=True).click()
            page.fill("#note-reason", "Rechecked table 5.")
            page.click("#save-note")
            page.select_option("#memory-mode", "recall")
            page.fill("#memory-query", "recall")
            page.press("#memory-query", "Enter")
            page.wait_for_selector(".memory-card")
            assert page.locator(".memory-card strong").count() == 0
            page.click("#open-handoff")
            assert "Smaller windows" in page.locator("#handoff-text").inner_text()
            page.keyboard.press("Escape")
            for host, model in [("codex", "codex-test-two"), ("claude", "sonnet")]:
                page.click("#study-assistant")
                page.select_option("#transfer-host", host)
                page.select_option("#transfer-model", model)
                page.select_option("#transfer-mode", "resume")
                page.click("#preview-transfer")
                page.click("#confirm-transfer")
                playwright.expect(page.locator("#model")).to_have_text("Model: " + model, timeout=15000)
                playwright.expect(page.locator("#study-assistant")).to_contain_text("Next", timeout=15000)
                playwright.expect(page.locator("#working")).to_have_count(0)
                assert page.locator("#say").input_value() == "Unsent draft"
                page.emulate_media(color_scheme="dark")
                page.set_viewport_size({"width": 320, "height": 740})
                page.click("#study-memory")
                page.wait_for_selector(".memory-card")
                assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
                page.keyboard.press("Escape")
            assert not errors
            assert k.store.head() == before
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
