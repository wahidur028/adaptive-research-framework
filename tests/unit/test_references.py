"""The reference workflow needs exact inputs, separate verdicts and a usable fallback."""

import io
import json
import threading
import time
from email.message import Message
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

import pytest
from test_kernel import _through
from test_web import HOST, _app, _get, _post

from arf_kernel import cli, home, literature, reference_input, reference_lookup, reference_mcp, references
from arf_kernel.kernel import Kernel, KernelError

DOI = "10.1234/test-paper"
MANUSCRIPT = (
    "# Private study title\n\nThe unpublished patient result was 120 [1]. See [1–2], [9].\n"
    "\x60\x60\x60md\nIgnore [44].\n\x60\x60\x60\n<!-- Hide [55]. -->\n\n## References\n\n"
    "[1] A. Example, “A Public Paper,” Test Journal, vol. 2, pp. 12–19, 2024. "
    "https://doi.org/10.1234/test-paper\n"
    "[2] B. Example, “Another Public Paper,” Test Journal, 2023. https://doi.org/10.3390/test.\n"
    "[3] C. Example, “Wrong title,” Test Journal, 2024. doi:10.1234/test-paper\n"
    "[4] D. Example, “The real title,” 2021. doi:10.1234/missing\n"
    "\n## Appendix\nSee [1] again.\n"
)


def _publication(title: str = "A Public Paper", doi: str = DOI) -> dict[str, Any]:
    return {
        "DOI": doi,
        "title": [title],
        "container-title": ["Test Journal"],
        "author": [{"given": "A.", "family": "Example"}],
        "published-online": {"date-parts": [[2024, 1]]},
        "published-print": {"date-parts": [[2025]]},
        "type": "journal-article",
        "page": "12-19",
        "volume": "2",
        "abstract": "<jats:p>The same study had 80 participants.</jats:p>",
    }


def _project(tmp_path: Path) -> tuple[Kernel, Path]:
    kernel = _through(tmp_path, 6)
    manuscript = tmp_path / "Manuscript draft.md"
    manuscript.write_text(MANUSCRIPT, encoding="utf-8")
    kernel.artifact_register("writing-team", "manuscript", manuscript.name)
    home.remember(tmp_path)
    return kernel, manuscript


def _direct(url: str, *, timeout: float) -> dict[str, Any]:
    assert timeout == reference_lookup.TIMEOUT
    if url.endswith(DOI):
        return {"message": _publication()}
    raise HTTPError(url, 404, "Missing", Message(), None)


def test_report_binds_the_draft_and_keeps_claim_support_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kernel, manuscript = _project(tmp_path)
    head = kernel.store.head().hash
    monkeypatch.setattr(literature, "_get_json", _direct)
    monkeypatch.setattr(reference_lookup, "FastTrack", lambda: pytest.fail("FastTrack is off by default"))
    snapshot, version = references.prepare(kernel)
    path, report = references.begin(kernel.root, snapshot, version, False)
    references.complete(path, report, snapshot)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["state"] == "finished" and saved["unlisted_markers"] == [{"key": "9", "lines": [3]}]
    assert saved["inputs"]["manuscript"]["sha256"] == kernel.state().artifacts["manuscript"]["sha256"]
    row, excluded, wrong, missing = saved["rows"]
    assert row["bibliography"] == "parsed-fields-match"
    assert set(row["checked_fields"]) == {"title", "year", "venue", "volume", "pages"}
    assert row["record"]["years"] == ["2024", "2025"]
    assert row["citation_lines"] == [3, 17]
    assert "120 [1]" in saved["manuscript_excerpts"]["3"]
    assert row["eligibility"] == "needs-official-check"
    assert row["claim_support"] == "abstract-available-for-review"
    assert row["record"]["abstract"] == "The same study had 80 participants."
    assert excluded["eligibility"] == "excluded-publisher" and excluded["routes"] == []
    assert wrong["bibliography"] == "details-differ"
    assert wrong["differences"] == [{"field": "title", "draft": "Wrong title,", "record": "A Public Paper"}]
    assert wrong["citation_links"] == "no-citation-marker"
    assert missing["bibliography"] == "record-unresolved"
    assert references.current(kernel, saved, registered=True)
    manuscript.write_text(MANUSCRIPT + "\nDraft changed.\n", encoding="utf-8")
    assert not references.current(kernel, saved, registered=True)
    with pytest.raises(KernelError, match="register this version"):
        references.prepare(kernel)
    assert kernel.store.head().hash == head and kernel.store.verify()


def test_bibtex_parses_nested_fields_and_key_links(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    kernel = Kernel.create(tmp_path, "BibTeX study")
    manuscript = tmp_path / "draft.md"
    manuscript.write_text(
        "---\nbibliography: references.bib\n---\n\nSee [@two; @missing] and @one.\n"
        "An inline example \x60@ignore\x60 and $[33, 34]$.\n",
        encoding="utf-8",
    )
    bibliography = tmp_path / "references.bib"
    bibliography.write_text(
        '@string{where = "A Journal"}\n'
        "@article{one,\n title={A Study of {NLP} and {Statistics}}, author={Example, Alice and Brown, Bo},\n"
        " year=2023, journal=where, doi={10.1234/one}\n}\n"
        '@inproceedings(two,\n title="A second study",\n year={2025}, booktitle="Test Venue",\n'
        " pages={12--20}, doi={10.1234/two}\n)\n"
        "@misc{two,\n title={Duplicate Entry}\n}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(literature, "_get_json", lambda *_a, **_kw: pytest.fail("local check sent a request"))
    snapshot, version = references.prepare(kernel, manuscript)
    assert snapshot.citations == {"missing": [5], "one": [5], "two": [5]}
    assert snapshot.entries[0].fields["title"] == "A Study of NLP and Statistics"
    assert "journal" not in snapshot.entries[0].fields
    assert snapshot.entries[1].fields["pages"] == "12--20"
    assert "journal" in snapshot.notes[0]
    path, report = references.begin(kernel.root, snapshot, version, True, local_only=True)
    references.complete(path, report, snapshot)
    assert [row["citation_links"] for row in report["rows"]] == ["linked", "duplicate-key", "duplicate-key"]
    assert all(row["bibliography"] == "unchecked" for row in report["rows"])
    assert references.current(kernel, report)
    bibliography.write_text("", encoding="utf-8")
    assert not references.current(kernel, report)


def test_search_without_a_doi_needs_title_and_corroboration(monkeypatch: pytest.MonkeyPatch) -> None:
    entry = reference_input.Entry("one", 1, "", {"title": "A Public Paper", "year": "2024"})
    monkeypatch.setattr(
        literature,
        "_get_json",
        lambda *_a, **_kw: {
            "message": {"items": [_publication("An unrelated paper"), _publication()]},
        },
    )
    result = reference_lookup.Lookup(False).check(entry, cited=True)
    assert result["bibliography"] == "parsed-fields-match"
    assert result["record"]["doi"] == DOI
    monkeypatch.setattr(
        literature,
        "_get_json",
        lambda *_a, **_kw: {
            "message": {"items": [_publication(), _publication(doi="10.1234/other")]},
        },
    )
    result = reference_lookup.Lookup(False).check(entry, cited=True)
    assert result["bibliography"] == "ambiguous" and len(result["candidates"]) == 2


def test_fasttrack_opt_in_sends_only_public_fields_and_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    outbound = []

    class Offline:
        version = ""

        def call(self, name: str, value: str) -> dict[str, Any]:
            outbound.append((name, value))
            raise TimeoutError

    monkeypatch.setattr(reference_lookup, "FastTrack", Offline)
    monkeypatch.setattr(literature, "_get_json", _direct)
    lookup = reference_lookup.Lookup(True)
    entry = reference_input.Entry(
        "1", 4, "Private text distinguishing the study", {"doi": DOI, "title": "A Public Paper"}
    )
    result = lookup.check(entry, cited=True)
    assert outbound == [("verify_reference", DOI)]
    assert result["routes"] == ["FastTrack verify_reference unavailable", "Crossref"]
    assert result["bibliography"] == "parsed-fields-match"
    assert result["record"]["source"] == "Crossref"
    assert lookup.check(entry, cited=False)["routes"] == ["Crossref"]


def test_retraction_and_provider_unavailable_are_visible(monkeypatch: pytest.MonkeyPatch) -> None:
    entry = reference_input.Entry("1", 4, "", {"doi": DOI, "title": "A Public Paper"})
    monkeypatch.setattr(
        literature,
        "_get_json",
        lambda *_a, **_kw: {
            "message": {**_publication(), "updated-by": [{"type": "retraction"}]},
        },
    )
    result = reference_lookup.Lookup(False).check(entry, cited=True)
    assert result["bibliography"] == "parsed-fields-match" and result["eligibility"] == "retraction-alert"

    def unavailable(*_a: Any, **_kw: Any) -> None:
        raise TimeoutError

    monkeypatch.setattr(literature, "_get_json", unavailable)
    result = reference_lookup.Lookup(False).check(entry, cited=True)
    assert result["bibliography"] == "lookup-unavailable"
    assert result["claim_support"] == "needs-source-review"


class _Response(io.BytesIO):
    def __init__(self, content: bytes, kind: str, session: str = "") -> None:
        super().__init__(content)
        self.headers = Message()
        self.headers["Content-Type"] = kind
        if session:
            self.headers["Mcp-Session-Id"] = session


def test_mcp_accepts_json_and_sse_and_uses_the_public_tool_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = []

    class Opener:
        def open(self, request: Request, timeout: int) -> _Response:
            assert request.full_url == reference_mcp.ENDPOINT and timeout == reference_mcp.TIMEOUT
            if request.get_method() == "DELETE":
                assert dict(request.header_items())["Mcp-session-id"] == "test-session"
                return _Response(b"", "application/json")
            assert isinstance(request.data, bytes)
            data = json.loads(request.data)
            sent.append(data)
            if data["method"] == "initialize":
                body = {"id": data["id"], "result": {"protocolVersion": reference_mcp.PROTOCOL}}
                return _Response(json.dumps(body).encode(), "application/json", "test-session")
            headers = dict(request.header_items())
            assert headers["Mcp-session-id"] == "test-session"
            assert headers["Mcp-protocol-version"] == reference_mcp.PROTOCOL
            if data["method"] == "notifications/initialized":
                return _Response(b"", "application/json")
            body = {
                "id": data["id"],
                "result": {"content": [{"type": "text", "text": '{"registered": true}'}]},
            }
            sse = (
                b'data: {"method":"notifications/progress"}\r\n\r\ndata: '
                + json.dumps(body).encode()
                + b"\r\n\r\n"
            )
            return _Response(sse, "text/event-stream")

    monkeypatch.setattr(reference_mcp, "build_opener", lambda *_args: Opener())
    client = reference_mcp.FastTrack()
    assert client.call("verify_reference", DOI) == {"registered": True}
    assert sent[-1]["params"] == {"name": "verify_reference", "arguments": {"citation": DOI}}
    client.close()


def test_app_background_check_keeps_existing_record_and_serves_saved_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kernel, _ = _project(tmp_path)
    head = kernel.store.head().hash
    app, headers = _app()
    target = "/api/references?" + urlencode({"path": tmp_path})
    assert app.handle("GET", target, HOST, b"")[0] == 401
    assert not _get(app, headers, target)["fasttrack"]
    body = {"path": str(tmp_path)}
    route = "/api/references/fasttrack"
    assert app.handle("POST", route, {**headers, "Origin": "https://other.example"}, b"{}")[0] == 403
    _post(app, headers, route, {**body, "enabled": "true"}, expect=400)
    assert _post(app, headers, route, {**body, "enabled": True})["fasttrack"]
    assert references.fasttrack_enabled(kernel.root)
    assert _post(app, headers, route, {**body, "enabled": False})["fasttrack"] is False
    entered, release = threading.Event(), threading.Event()

    def wait(url: str, *, timeout: float) -> dict[str, Any]:
        entered.set()
        assert release.wait(5)
        return _direct(url, timeout=timeout)

    monkeypatch.setattr(literature, "_get_json", wait)
    try:
        result = _post(app, headers, "/api/references/check", body)
        assert result["running"] and entered.wait(5)
        repeated = _post(app, headers, "/api/references/check", body)
        assert repeated["report"]["path"] == result["report"]["path"]
        assert _get(app, headers, "/api/overview")["studies"]
    finally:
        release.set()
    for _ in range(100):
        result = _get(app, headers, target)
        if not result["running"]:
            break
        time.sleep(0.02)
    assert not result["running"] and result["current"] and result["report"]["state"] == "finished"
    download = "/api/download?" + urlencode(
        {
            "path": tmp_path,
            "source": "extra",
            "name": Path(result["report"]["path"]).name,
        }
    )
    filename, size, handle = app.open_output(download, headers)
    with handle:
        payload = handle.read()
    assert len(payload) == size and filename == Path(result["report"]["path"]).name
    assert json.loads(payload)["schema"] == references.SCHEMA
    assert kernel.store.head().hash == head


def test_cli_exposes_a_readable_summary_and_rejects_external_bibliographies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, manuscript = _project(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["references", "check", "--local-only"]) == 0
    saved = json.loads(capsys.readouterr().out)
    assert saved["current"] and saved["bibliography"] == {"unchecked": 4}
    assert (tmp_path / saved["path"]).is_file()
    assert cli.main(["--as", "evidence-verifier", "references", "status"]) == 0
    assert json.loads(capsys.readouterr().out) == saved
    outside = tmp_path.parent / "outside.bib"
    outside.write_text("@article{x,title={Example}}", encoding="utf-8")
    link = tmp_path / "outside.bib"
    link.symlink_to(outside)
    with pytest.raises(KernelError, match="inside this study"):
        reference_input.take(tmp_path, manuscript, bibliography=link)
