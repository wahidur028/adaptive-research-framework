"""Publication checks preserve registered data and the local app's download boundary."""

import json
import shutil
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlencode

import pytest
from test_follow_up_downloads import study
from test_web import PORT

from arf_kernel import publication, sessions, web
from arf_kernel.kernel import KernelError


def assistant(parent: str | None, *blocks: Mapping[str, object]) -> dict[str, object]:
    return {"type": "assistant", "parent_tool_use_id": parent, "message": {"content": list(blocks)}}


def task(id: str, role: str, tool: str = "Agent") -> dict[str, object]:
    return {"type": "tool_use", "id": id, "name": tool, "input": {"subagent_type": role}}


def test_parallel_and_nested_teams_are_named_by_their_own_tool_id() -> None:
    teams: dict[str, str] = {}
    root = assistant(
        None, task("writer", "arf:writing-team"), task("panel", "arf:contribution-panel", "Task")
    )
    assert "Writing team" in sessions.entries(root, teams)[0]["text"]
    text = {"type": "text", "text": "Read the complete PDF."}
    assert sessions.entries(assistant("panel", text), teams)[0]["team_name"] == "Contribution panel"
    got = sessions.entries(assistant("writer", text, task("check", "arf:evidence-verifier")), teams)
    assert [entry["team_name"] for entry in got] == ["Writing team", "Writing team"]
    assert "Evidence verifier" in got[1]["text"]
    assert sessions.entries(assistant("check", text), teams)[0]["team_name"] == "Evidence verifier"
    assert sessions.entries(assistant("unknown", text), teams) == [{"who": "team", "text": text["text"]}]
    assert sessions.entries(assistant(None, text), teams) == [{"who": "lead", "text": text["text"]}]
    assert sessions.entries(assistant("writer", text), {}) == [{"who": "team", "text": text["text"]}]
    assert sessions.entries({"type": "assistant", "message": "bad"}, teams) == []


def test_publication_reports_invalid_source_and_keeps_its_text(tmp_path: Path) -> None:
    source = tmp_path / "paper.md"
    source.write_text(
        "# A proof\n\n<script>not executable</script>\n\n"
        "| Header A | Header B |\n| --- | --- |\n| A | B | unplanned value |\n\n"
        "![Figure 1. A chart](https://example.com/figure.png)\n\n"
        "[safe](https://doi.org/10.1/test) and [unsafe](javascript:alert)\n\nLast phrase.\n",
        encoding="utf-8",
    )
    proof, body, digest = publication.from_file(tmp_path, source)
    assert proof.tables == proof.figures == 1
    assert len(proof.issues) == 3
    assert "<script>" not in body and "&lt;script&gt;" in body
    assert 'href="https://doi.org/10.1/test"' in body and 'href="javascript:' not in body
    assert "unplanned value" in body and "Last phrase." in body
    assert "<thead>" in body and "<img" not in body
    assert len(digest) == 64
    with pytest.raises(KernelError, match="changed after"):
        publication.from_file(tmp_path, source, "old checksum")
    with pytest.raises(KernelError, match="Resolve the proof issues"):
        publication.save_pdf(proof, body, "paper")


def test_print_view_requires_local_session_and_current_file(tmp_path: Path) -> None:
    k, _ = study(tmp_path / "study")
    app = web.App(PORT, claude="")
    host = {"Host": f"127.0.0.1:{PORT}"}
    target = "/api/print?" + urlencode({"path": str(k.root), "kind": "report"})
    before = k.store.head().hash
    assert app.handle("GET", target, host, b"")[0] == 401
    login = app.handle("GET", f"/login?key={app.login_key()}", host, b"")
    trusted = {**host, "Cookie": login[1]["Set-Cookie"].split(";")[0]}
    status, headers, proof = app.handle("GET", target, trusted, b"")
    assert status == 200
    assert (
        headers["Content-Type"].startswith("text/html")
        and "img-src data:" in headers["Content-Security-Policy"]
    )
    assert b"Save as PDF" in proof and b"Saved report." in proof
    assert app.handle("GET", target, {**trusted, "Host": "outside.invalid"}, b"")[0] == 403
    assert app.handle("GET", target.replace("kind=report", "kind=%2Earf"), trusted, b"")[0] == 404
    kpath = k.root / k.state().artifacts["report"]["path"]
    kpath.write_text("changed", encoding="utf-8")
    code, _, data = app.handle("GET", target, trusted, b"")
    assert code == 409 and "changed" in json.loads(data)["error"]
    assert k.store.head().hash == before


def test_publication_pdf_rejects_incomplete_bytes(tmp_path: Path) -> None:
    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"%PDF-1.4\nThis is an interrupted write.")
    with pytest.raises(KernelError, match="not complete"):
        publication.check_pdf(tmp_path, pdf)


def test_figure_data_and_empty_table_cells_are_preserved(tmp_path: Path) -> None:
    import base64

    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l1sAAAAASUVORK5CYII="
    (tmp_path / "figure.png").write_bytes(base64.b64decode(png))
    source = tmp_path / "paper.md"
    source.write_text(
        "# Proof\n\n![Figure](figure.png)\n\n|A|B|C|\n|---|---|---|\n||A \\| B||\n", encoding="utf-8"
    )
    proof, body, _ = publication.from_file(tmp_path, source)
    assert not proof.issues
    assert f'src="data:image/png;base64,{png}"' in body
    assert "<td></td><td>A | B</td><td></td>" in body


@pytest.mark.parametrize(
    ("programs", "expected"),
    [
        (
            {"chromium": "/fixtures/chromium", "pdftotext": "/fixtures/pdftotext"},
            {"pdf_export_browser": "/fixtures/chromium", "pdf_text_check": "/fixtures/pdftotext"},
        ),
        ({}, {"pdf_export_browser": None, "pdf_text_check": None}),
    ],
)
def test_tool_discovery_adapts_to_the_host_outside_a_study(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    programs: dict[str, str],
    expected: dict[str, str | None],
) -> None:
    from arf_kernel.cli import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(publication, "platform", "linux")  # Exercise PATH discovery alone.
    monkeypatch.setattr(shutil, "which", programs.get)
    assert main(["publication", "capabilities"]) == 0
    assert json.loads(capsys.readouterr().out) == expected
    assert list(tmp_path.iterdir()) == []
