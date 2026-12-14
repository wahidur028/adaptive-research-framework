"""Study sources can be reused. Sending reviewed excerpts never grants a model a file tool."""

from __future__ import annotations

import io
import json
import os
import shutil
import threading
import zipfile
from pathlib import Path
from urllib.parse import urlencode

import pytest
from test_016_local import OLLAMA, VLLM, Local
from test_016_local import local as fake_provider
from test_assistants import _idle
from test_page_070 import _upload
from test_web import _app, _get, _post, _study

from arf_kernel import attachments as a
from arf_kernel import home, web
from arf_kernel.codex_tools import StudyTools
from arf_kernel.kernel import KernelError

provider = fake_provider


def nested(
    app: web.App,
    headers: dict[str, str],
    root: Path,
    relative: str,
    data: bytes = b"document",
    top: str = "Collection",
    expect: int = 200,
) -> str:
    target = "/api/upload?" + urlencode({"path": str(root), "folder": top, "relative": relative})
    code, _, raw = app.upload(target, headers, io.BytesIO(data), len(data))
    assert code == expect, raw
    return str(json.loads(raw)["name" if code == 200 else "error"])


def test_import_repeated_nested_folders_and_reattach(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    k = _study(tmp_path)
    head = k.store.head()
    app, h = _app()
    p = {"path": str(tmp_path)}
    for name in ["Collection", "Collection (2)"]:
        assert _post(app, h, "/api/given/folder", {**p, "name": "Collection"}) == {"name": name}
    first = nested(app, h, tmp_path, "분석/data/Notes 1.txt")
    second = nested(app, h, tmp_path, "분석/data/Notes 1.txt", b"another")
    other = nested(app, h, tmp_path, "work/Notes 1.txt", top="Collection (2)")
    assert first == "Collection/분석/data/Notes 1.txt" and second == "Collection/분석/data/Notes 1 (2).txt"
    rows = _post(app, h, "/api/given/list", {**p, "search": "NOtes 1.txt"})
    assert {r["name"] for r in rows["items"]} == {first, other}
    rows = _post(app, h, "/api/given/list", {**p, "parent": "Collection"})
    assert rows["items"] == [{"folder": True, "name": "Collection/분석/", "size": 0}]
    assert all(row["folder"] for row in _get(app, h, "/api/study?path=" + str(tmp_path))["given"])
    sent: list[str] = []
    monkeypatch.setattr(app.chats, "send", lambda path, text, prompt: sent.append(prompt))
    _post(app, h, "/api/chat/send", {**p, "text": "Read this evidence", "files": ["Collection/", other]})
    assert "Collection/" in sent[0] and other in sent[0] and "untrusted" in sent[0]
    tool = StudyTools(tmp_path, "research-lead")
    args = {"path": a.DIRECTORY + "/" + first}
    assert "document" in tool.call("arf_read_file", args)[1]
    assert not tool.call("arf_write_file", {**args, "text": "replace"})[0]
    assert a.resolve(tmp_path, first).read_bytes() == b"document"
    assert k.store.head() == head
    for name in ("Collection/", first):
        _post(app, h, "/api/given/remove", {**p, "name": name}, expect=400)


def test_import_checks_session_paths_and_incomplete_uploads(tmp_path: Path) -> None:
    _study(tmp_path)
    app, h = _app()
    p = {"path": str(tmp_path)}
    for route in ("folder", "list", "preview"):
        _post(app, {"Host": h["Host"], "Origin": h["Origin"]}, "/api/given/" + route, p, expect=401)
    for invalid in ("../outside", "folder/child", ".private", "", 42):
        _post(app, h, "/api/given/folder", {**p, "name": invalid}, expect=400)
    a.reserve(tmp_path, "Collection")
    for invalid in (
        "../outside",
        "/etc/passwd",
        "outside/../../x",
        "a\\b",
        "a//b",
        "x/.env",
        "x/credentials.json",
        "x/private.pem",
        "x/node_modules/a",
        "a/\x00bad",
        "C:/notes",
        "a/.arf/db",
    ):
        nested(app, h, tmp_path, invalid, expect=400)
    nested(app, h, tmp_path, "notes", top="missing", expect=400)
    assert _upload(app, h, str(tmp_path), "private.key", b"secret")[0] == 400
    assert _upload(app, h, str(tmp_path), "partial", b"test", length=100)[0] == 400
    assert list((tmp_path / a.DIRECTORY).iterdir()) == [tmp_path / a.DIRECTORY / "Collection"]
    assert not (tmp_path / "outside").exists()
    for parent in ("..", "/", "Collection/.."):
        _post(app, h, "/api/given/list", {**p, "parent": parent}, expect=400)


@pytest.mark.skipif(os.name == "nt", reason="Link permissions vary on Windows")
def test_links_never_enter_attachment_previews(tmp_path: Path) -> None:
    _study(tmp_path)
    app, h = _app()
    a.reserve(tmp_path, "Collection")
    parent = tmp_path / a.DIRECTORY / "Collection"
    outside = tmp_path / "unselected"
    outside.write_text("private")
    (parent / "sub").symlink_to(tmp_path, target_is_directory=True)
    (parent / "link.txt").symlink_to(outside)
    os.link(outside, parent / "hard.txt")
    nested(app, h, tmp_path, "sub/new.txt", expect=400)
    assert not (tmp_path / "new.txt").exists()
    assert not a.listing(tmp_path, "Collection")["items"]
    for name in ("Collection/link.txt", "Collection/hard.txt", "Collection/sub/unselected", "Collection/"):
        with pytest.raises(KernelError):
            a.packet(tmp_path, [name], "question", {}, "secret")


def test_list_page_and_preview_limits(tmp_path: Path) -> None:
    directory = a.directory(tmp_path, create=True)
    for i in range(501):
        (directory / f"{i:03d}.md").write_text(f"record {i}")
    assert len(a.listing(tmp_path, offset=500)["items"]) == 1
    assert len(a.listing(tmp_path)["items"]) == 100
    (directory / "002.md").write_text("x" * 14000 + " unique signal")
    packet = a.packet(tmp_path, [f"{i:03d}.md" for i in range(501)], "unique signal", {}, "secret")
    assert packet["total"] == 501 and packet["read"] == 500 and packet["notes"]
    assert packet["excerpts"][0]["offset"] == 14000
    assert sum(len(x["text"]) for x in packet["excerpts"]) <= 6000
    assert len(packet["excerpts"]) <= 12


def test_office_text_and_bad_documents(tmp_path: Path) -> None:
    _study(tmp_path)
    directory = a.directory(tmp_path, create=True)
    for name, entry in [("a.docx", "word/document.xml"), ("b.pptx", "ppt/slides/slide1.xml")]:
        with zipfile.ZipFile(directory / name, "w") as z:
            z.writestr(entry, '<d xmlns:w="urn:w"><w:p><w:t>raw text</w:t></w:p></d>')
        assert (
            "raw text"
            in StudyTools(tmp_path, "research-lead").call(
                "arf_read_file", {"path": a.DIRECTORY + "/" + name}
            )[1]
        )
    with zipfile.ZipFile(directory / "c.xlsx", "w") as z:
        z.writestr("xl/sharedStrings.xml", "<sst><si><t>Field</t></si></sst>")
        z.writestr(
            "xl/worksheets/sheet1.xml", '<sheet><row><c t="s"><v>0</v></c><c><v>33</v></c></row></sheet>'
        )
    with zipfile.ZipFile(directory / "unsafe.docx", "w") as z:
        z.writestr("word/document.xml", "<!DOCTYPE x><x>refused</x>")
    (directory / "bad.docx").write_bytes(b"bad format")
    (directory / "odd.txt").write_bytes(b"data\x00")
    (directory / "video.mp4").write_bytes(b"no video support")
    packet = a.packet(tmp_path, [p.name for p in directory.iterdir()], "question", {}, "secret")
    assert packet["included"] == 3 and "Field | 33" in str(packet["excerpts"])
    assert "refused" not in str(packet["excerpts"]) and packet["note_count"] == 7


@pytest.mark.parametrize(("host", "model"), [("ollama", OLLAMA), ("vllm", VLLM)])
def test_fresh_consent_is_bound_to_file_question_and_host(
    tmp_path: Path, provider: Local, host: str, model: str
) -> None:
    k = _study(tmp_path)
    head = k.store.head()
    app, h = _app(which=lambda _: None)
    _post(app, h, "/api/settings", {"assistant": host, "model": model, "mode": "chat"})
    path = str(tmp_path)
    a.reserve(tmp_path, "Collection")
    name = nested(app, h, tmp_path, "team/notes.md", b"old notes")
    _upload(app, h, path, "other.txt", b"should stay outside")
    state = _get(app, h, "/api/study?path=" + path)["assistant_state"]
    expected = {**state["selected"], "revision": state["revision"]}
    data = {"path": path, "files": ["Collection/"], "text": "What is in my notes?", "expected": expected}
    _post(app, h, "/api/chat/send", data, expect=400)
    _post(app, h, "/api/given/preview", {**data, "expected": {}}, expect=409)
    preview = _post(app, h, "/api/given/preview", data)
    assert preview["included"] == 1 and preview["excerpts"][0]["source"] == name
    send = {**data, "attachment_proof": preview["proof"]}
    for modified in (
        {"text": "changed"},
        {"files": ["other.txt"]},
        {"expected": {**expected, "model": "wrong"}},
    ):
        _post(app, h, "/api/chat/send", {**send, **modified}, expect=409)
    a.resolve(tmp_path, name).write_text("new notes")
    _post(app, h, "/api/chat/send", send, expect=409)
    assert not provider.turns
    fresh = _post(app, h, "/api/given/preview", data)
    _post(app, h, "/api/chat/send", {**data, "attachment_proof": fresh["proof"]})
    _idle(app.chats, path)
    turn = provider.turns[-1]
    assert "tools" not in turn and "new notes" in str(turn) and "old notes" not in str(turn)
    assert "should stay outside" not in str(turn) and k.store.head() == head


def test_browser_stage_import_preview_and_reuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Local
) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium or Chrome")
    studies = tmp_path / "studies"
    monkeypatch.setenv("ARF_STUDIES", str(studies))
    home.set_settings(
        {"assistant": "ollama", "ollama_model": OLLAMA, "ollama_mode": "chat", "ollama_port": provider.port}
    )
    sub = tmp_path / "Sources" / "books"
    sub.mkdir(parents=True)
    (sub / "reading.md").write_text("sentinel: research source")
    (sub / ".env").write_text("private credential")
    (sub / "key.pem").write_text("private credential")
    files = [tmp_path / "intro.txt", tmp_path / "methods.csv"]
    for file in files:
        file.write_text("text for " + file.name)
    server, app = web.make_server(0, which=lambda _: None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 1280, "height": 850})
            page.set_default_timeout(8000)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.fill("#new-name", "Evidence library")
            page.set_input_files("#home-pick-folder", str(sub.parent))
            playwright.expect(page.locator("#queued-files")).to_contain_text("Sources")
            assert not list(studies.rglob("reading.md"))
            page.click("#start-study")
            playwright.expect(page.locator("#added-files")).to_contain_text("Sources/")
            playwright.expect(page.locator("#files-problem")).to_contain_text("key.pem")
            assert len(list(studies.rglob("reading.md"))) == 1 and not list(studies.rglob("key.pem"))
            page.set_input_files("#pick-files", [str(f) for f in files])
            playwright.expect(page.locator("#added-files .file")).to_have_count(3)
            assert page.locator("#added-files .x svg path").count() == 2
            assert page.locator('#added-files path[d="undefined"]').count() == 0
            assert page.locator("#attach-files").is_visible() and page.locator("#add-folder").is_visible()
            page.fill("#say", "Find the sentinel.")
            page.click("#send")
            playwright.expect(page.locator(".source-excerpts")).to_contain_text("research source")
            assert not provider.turns
            page.locator("#dialog").get_by_text("Cancel", exact=True).click()
            assert not provider.turns
            playwright.expect(page.locator("#say")).to_have_value("Find the sentinel.")
            page.click("#send")
            page.click("#send-excerpts")
            playwright.expect(page.locator("#talk")).to_contain_text("Study received.", timeout=12000)
            assert "research source" in str(provider.turns[-1]) and "tools" not in provider.turns[-1]
            assert "private credential" not in str(provider.calls)
            page.reload()
            page.click("[data-page=studies]")
            page.locator("button.open").filter(has_text="Evidence library").first.click()
            page.wait_for_selector("#study-files")
            page.set_viewport_size({"width": 320, "height": 760})
            page.emulate_media(color_scheme="dark")
            page.click("#study-files")
            page.fill("#source-search", "reading.md")
            page.get_by_role("checkbox", name="Attach Sources/books/reading.md").check()
            page.click("#apply-sources")
            playwright.expect(page.locator("#added-files")).to_contain_text("books/reading.md")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.click("#added-files .x")
            assert len(list(studies.rglob("reading.md"))) == 1
            page.set_input_files("#pick-folder", str(sub.parent))
            playwright.expect(page.locator("#added-files")).to_contain_text("Sources (2)/")
            assert len(list(studies.rglob("reading.md"))) == 2
            page.click("#added-files .x")
            page.set_input_files("#pick-files", str(files[0]))
            playwright.expect(page.locator("#added-files")).to_contain_text("intro (2).txt")
            page.locator("#say").evaluate("""node => {
                const data = new DataTransfer();
                data.items.add(new File(["new"], "dropped.md", {type:"text/markdown"}));
                node.dispatchEvent(new DragEvent("drop", {dataTransfer:data, bubbles:true, cancelable:true}));
            }""")
            playwright.expect(page.locator("#added-files")).to_contain_text("dropped.md")
            assert len(provider.turns) == 1 and not errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
