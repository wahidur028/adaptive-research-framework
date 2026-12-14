"""Exercise real local filesystem semantics on Linux, macOS and Windows."""

from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from arf_kernel.routing.limits import Limits
from arf_kernel.routing.models import Hold, Target
from arf_kernel.routing.policy import Grant
from arf_kernel.routing.review import Panel
from arf_kernel.routing.secure_io import open_evidence


@pytest.fixture
def study(tmp_path: Path) -> Path:
    # macOS can expose its temp directory through a symlink.
    root = tmp_path.resolve() / "연구 study"
    root.mkdir()
    return root


def test_concurrent_first_use_respects_shared_budget(study: Path) -> None:
    path = study / "records" / "limits.db"
    grant = Grant(Target("ollama", "extractor"), "account", "version", True)

    def reserve(_: int) -> bool:
        try:
            Limits(path).begin("research-team", grant, {"study_attempts": 2})
        except Hold as exc:
            assert "Resource limit reached" in str(exc)
            return False
        return True

    with ThreadPoolExecutor(max_workers=6) as workers:
        assert sum(workers.map(reserve, range(12))) == 2
    assert Limits(path).summary()["attempts"] == 2
    Limits(path).marker.unlink()
    with pytest.raises(Hold, match="Incomplete resource history"):
        Limits(path).summary()
    assert not Limits(path).marker.exists()


def test_panel_lock_excludes_other_process_and_reopens(study: Path) -> None:
    path = study / "panel.db"
    stale = path.with_name(path.name + ".lock")
    stale.write_bytes(b"do not truncate")
    code = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from arf_kernel.routing.models import Hold
from arf_kernel.routing.review import Panel
try:
    Panel(Path(sys.argv[2])).history('T1')
except Hold as exc:
    if 'already active' in str(exc):
        sys.exit(0)
    raise
raise AssertionError('review lock ignored')
"""
    with Panel(path)._journal():
        subprocess.run(
            [sys.executable, "-IB", "-c", code, str(Path(__file__).resolve().parents[2] / "src"), str(path)],
            check=True,
            timeout=10,
        )
    assert Panel(path).history("T1") == []
    assert stale.read_bytes() == b"do not truncate"
    if sys.platform != "win32":
        assert path.stat().st_mode & 0o077 == 0


def test_binary_handle_pins_original_evidence_and_closes(study: Path) -> None:
    folder = study / "research"
    folder.mkdir()
    leaf = folder / "résumé.md"
    data = b"first\r\nsecond\n\x1aend"
    leaf.write_bytes(data)
    moved = folder.with_name("moved")
    with open_evidence(study, [folder.name, leaf.name]) as fd:
        if sys.platform == "win32":
            with pytest.raises(PermissionError):
                folder.rename(moved)
        else:
            folder.rename(moved)
            folder.mkdir()
            leaf.write_bytes(b"different")
        assert os.read(fd, 1024) == data
    with pytest.raises(OSError):
        os.fstat(fd)
    if sys.platform == "win32":
        folder.rename(moved)
    assert (moved / leaf.name).read_bytes() == data


@pytest.mark.parametrize(
    "parts", [[], [""], ["..", "outside.md"], ["a/b"], ["prefix\x00suffix"], ["a\\b"], ["."]]
)
def test_reject_noncomponents(study: Path, parts: list[str]) -> None:
    with pytest.raises(OSError), open_evidence(study, parts):
        pytest.fail("accepted invalid component")


def test_refuse_hardlinked_history_and_evidence(study: Path) -> None:
    original = study / "original"
    original.write_bytes(b"owner data")
    link = study / "linked"
    link.hardlink_to(original)
    with pytest.raises(OSError), open_evidence(study, [link.name]):
        pytest.fail("accepted a hard link")
    with pytest.raises(Hold):
        Limits(link).summary()
    with pytest.raises(Hold):
        Panel(link).history("T1")
    assert original.read_bytes() == b"owner data"


def test_refuse_directory_link_or_junction(study: Path) -> None:
    original = study.parent / "outside"
    original.mkdir()
    (original / "report.md").write_bytes(b"outside")
    alias = study / "alias"
    if sys.platform == "win32":
        # A local directory junction does not require symlink privileges.
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", "alias", "..\\outside"], cwd=study, check=True)
    else:
        alias.symlink_to(original, target_is_directory=True)
    try:
        with pytest.raises(OSError), open_evidence(study, [alias.name, "report.md"]):
            pytest.fail("followed a directory link")
        with pytest.raises(Hold):
            Limits(alias / "budget.db").summary()
        with pytest.raises(Hold):
            Panel(alias / "panel.db").history("T1")
        assert [p.name for p in original.iterdir()] == ["report.md"]
    finally:
        if sys.platform == "win32":
            alias.rmdir()
        else:
            alias.unlink()
