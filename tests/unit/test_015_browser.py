"""Real-browser checks for per-search consent and recoverable deletion."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

import pytest
from test_015_knowledge import write
from test_web import _study

from arf_kernel import memory, web
from arf_kernel.kernel import Kernel


def test_knowledge_and_deletion_browser(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium or Chrome")
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    other = tmp_path / "comparison"
    other.mkdir()
    write(_study(other), "Use fixed seeds for replication.", category="procedural")
    server, app = web.make_server(0, which=lambda _: None)
    path = app._new_study({"name": "Existing study"})["path"]
    k = Kernel.open(path)
    write(k, "The baseline passed.", tags="measure")
    write(k, "The baseline failed.", tags="measure")
    app.chats._save(path, {"entries": [{"text": "An old message", "who": "lead"}]})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(9000)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.click("[data-page=studies]")
            page.locator("button.open", has_text="Existing study").click()
            page.click("#study-memory")
            page.select_option("#memory-mode", "conflicts")
            page.locator(".compare-note").first.click()
            page.click("#distinguish")
            page.fill("#note-reason", "These refer to different folds.")
            page.click("#save-note")
            page.locator("#memory-filters summary").click()
            page.fill("#filter-tag", "measure")
            page.click("#memory-query")
            playwright.expect(page.locator(".memory-card")).to_have_count(2)
            page.click("#compare-studies")
            page.fill("#comparison-query", "reproducibility")
            page.click("#search-comparison")
            playwright.expect(page.locator("#dialog")).to_contain_text("Select one to eight")
            page.locator(".memory-choice input").check()
            page.click("#search-comparison")
            page.get_by_role("button", name="Review import").click()
            page.click("#save-note")
            page.locator(".memory-card", has_text="replication").wait_for()
            assert memory.query(k, memory.OWNER, "pending")["total"] == 1
            page.click("#compare-studies")
            assert not page.locator(".memory-choice input").is_checked()
            page.keyboard.press("Escape")
            page.click("#history-list button")
            page.click("#clear-history")
            page.get_by_role("button", name="Cancel").click()
            assert app.chats.read(path, 0)["total"] == 1
            page.click("#clear-history")
            page.click("#confirm-history-action")
            page.wait_for_selector(".done")
            assert (
                app.chats.read(path, 0)["total"] == 0
                and memory.query(k, memory.OWNER, "search")["total"] == 3
            )
            k.store.close()
            page.emulate_media(color_scheme="dark")
            page.set_viewport_size({"width": 320, "height": 740})
            page.locator(".card.study", has_text="Existing study").locator(".trash-study").click()
            page.click("#confirm-history-action")
            playwright.expect(page.locator("#study-trash")).to_have_text("Trash (1)")
            page.click("#study-trash")
            page.click(".restore-study")
            page.click("#confirm-history-action")
            playwright.expect(page.locator("#study-trash")).to_have_text("Trash (0)")
            page.locator(".card.study", has_text="Existing study").locator(".trash-study").click()
            page.click("#confirm-history-action")
            playwright.expect(page.locator("#study-trash")).to_have_text("Trash (1)")
            page.click("#study-trash")
            page.click(".purge-study")
            page.fill("#deletion-name", "Wrong")
            assert page.is_disabled("#confirm-history-action")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            page.fill("#deletion-name", "Existing study")
            page.click("#confirm-history-action")
            playwright.expect(page.locator("#study-trash")).to_have_text("Trash (0)")
            assert not Path(path).exists() and (other / ".arf" / "record.db").exists()
            assert not errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
