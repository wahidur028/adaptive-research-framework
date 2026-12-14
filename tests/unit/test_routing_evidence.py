"""Blinded native review evidence without side effects on ARF's task gates."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from test_018_checklist import change, deliver, row, verify
from test_tasks import assign, review
from test_web import _study

from arf_kernel import checklist as c
from arf_kernel import routing_evidence as evidence
from arf_kernel import tasks
from arf_kernel.kernel import KernelError


def test_only_submitted_evidence_enters_packet(tmp_path: Path) -> None:
    k = _study(tmp_path)
    objective = "Count 你 and 🐕"
    key = c.add(k, c.USER, objective)[0]
    name = "results/table.csv"
    path = tmp_path / name
    path.parent.mkdir()
    data = "你,🐕\r\n1,2\r\n"
    path.write_bytes(data.encode())
    (tmp_path / "private-notes.txt").write_text("Other private information")
    for task in ("W87", key):
        with pytest.raises(KernelError):
            evidence.packet(tmp_path, task)
    change(k, key, c.LEAD, "start")
    change(k, key, c.LEAD, "submit", output=name, location="private location", note="private findings")
    before = c.board(k)
    blob = evidence.packet(tmp_path, key)
    assert evidence.packet(tmp_path, key) == blob
    assert json.loads(blob) == {
        "format": "arf-panel-v1",
        "task": key,
        "objective": objective,
        "checks": [],
        "source": None,
        "outputs": [{"path": name, "sha256": hashlib.sha256(data.encode()).hexdigest(), "text": data}],
        "inputs": [],
    }
    assert c.board(k) == before
    verify(k, key)
    with pytest.raises(KernelError, match="submitted"):
        evidence.packet(tmp_path, key)


def test_team_approved_inputs_and_checks(tmp_path: Path) -> None:
    k = review(tmp_path)
    key = assign(k, "draft.md")
    tasks.update(k, "writing-team", key, "start")
    (tmp_path / "draft.md").write_text("Draft with search coverage.")
    tasks.update(k, "writing-team", key, "finish", attempt=1, note="Private history")
    blob = evidence.packet(tmp_path, key)
    assert "Private history" not in blob and "writing-team" not in blob
    obj = json.loads(blob)
    assert obj["task"] == "W1"
    assert obj["outputs"][0]["text"] == "Draft with search coverage."
    assert obj["checks"] == ["Disclose search coverage"]
    assert len(obj["inputs"]) == 1
    item = obj["inputs"][0]
    path = tmp_path / item["path"]
    assert item["path"] == "evidence-table.md"
    assert item["text"] == path.read_text()
    assert item["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_text("Different evidence")
    with pytest.raises(KernelError, match="submitted"):
        evidence.packet(tmp_path, key)


@pytest.mark.parametrize(
    ("name", "body", "message"),
    [
        ("report.txt", b" \n\t", "UTF-8"),
        ("report.txt", b"\xff\xfc", "UTF-8"),
        ("report.md", b"sample\x00", "UTF-8"),
        ("report.png", b"not valid", "UTF-8"),
        ("report.md", b"x" * (evidence.MAX_BYTES + 1), "128 KiB"),
        ("report.md", b'"' * (evidence.MAX_BYTES // 2), "128 KiB"),
        ("credentials.json", b"{}", "sensitive"),
        ("report.md", b'{"api_key":"PRIVATE"}', "credentials"),
    ],
)
def test_unsafe_inputs_fail_closed(tmp_path: Path, name: str, body: bytes, message: str) -> None:
    k = _study(tmp_path)
    key = c.add(k, c.USER, "Review the evidence")[0]
    (tmp_path / name).write_bytes(body)
    change(k, key, c.LEAD, "start")
    change(k, key, c.LEAD, "submit", output=name, location="evidence", note="private")
    with pytest.raises(KernelError, match=message) as error:
        evidence.packet(tmp_path, key)
    assert "PRIVATE" not in str(error.value)
    assert row(k, key)["status"] == "submitted"


@pytest.mark.parametrize("change_mode", ["edit", "symlink", "hardlink", "missing"])
def test_recheck_evidence_before_use(tmp_path: Path, change_mode: str) -> None:
    k = _study(tmp_path)
    key = c.add(k, c.USER, "Check results")[0]
    deliver(k, key)
    path = tmp_path / f"{key}.md"
    old = path.rename(tmp_path / "renamed.md")
    if change_mode == "symlink":
        path.symlink_to(old)
    elif change_mode == "hardlink":
        os.link(old, path)
    elif change_mode == "edit":
        path.write_text("changed")
    with pytest.raises(KernelError, match="submitted"):
        evidence.packet(tmp_path, key)


def test_upload_provenance_only(tmp_path: Path) -> None:
    k = _study(tmp_path)
    folder = tmp_path / "researcher-files"
    folder.mkdir(exist_ok=True)
    file = folder / "private.txt"
    file.write_text("PRIVATE UPLOAD")
    c.capture(k, c.Request("Files", "I added files for you.", [file.name], "final", "tools"), "tools")
    deliver(k, "T1")
    blob = evidence.packet(tmp_path, "T1")
    assert "PRIVATE UPLOAD" not in blob
    assert json.loads(blob)["source"] == {
        "path": "researcher-files/private.txt",
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    }
    file.write_text("changed")
    with pytest.raises(KernelError):
        evidence.packet(tmp_path, "T1")


def test_panel_packet_never_mints_pdf_receipts(tmp_path: Path) -> None:
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    if not shutil.which("pdfinfo") or not shutil.which("pdftotext"):
        pytest.skip("Needs Poppler")
    k = _study(tmp_path)
    folder = tmp_path / "researcher-files"
    folder.mkdir(exist_ok=True)
    pdf = canvas.Canvas(str(folder / "paper.pdf"))
    for page in (1, 2):
        pdf.drawString(60, 600, f"Private text page {page}")
        pdf.showPage()
    pdf.save()
    c.capture(k, c.Request("Files", "I added files for you.", ["paper.pdf"], "final", "tools"), "tools")
    change(k, "T1", c.LEAD, "start")
    change(k, "T1", c.LEAD, "read", start=1, end=2)
    (tmp_path / "review.md").write_text("Read both pages and assessed the inclusion criteria.")
    change(k, "T1", c.LEAD, "submit", output="review.md", location="section 1", note="Private result")
    before = evidence.packet(tmp_path, "T1")
    assert "Private text" not in before
    with pytest.raises(KernelError, match="all 2 pages"):
        verify(k, "T1")
    change(k, "T1", c.VERIFIER, "read", start=1, end=2)
    assert evidence.packet(tmp_path, "T1") == before
    verify(k, "T1")
