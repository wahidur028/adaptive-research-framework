"""Native desktop behavior and portable study paths. No provider or browser is launched."""

from __future__ import annotations

import json
import shutil
import sqlite3
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_kernel import _start

from arf_kernel import checklist, cli, files, guard, have, host, publication, retention, tracing
from arf_kernel.kernel import Kernel, KernelError


def test_study_artifact_paths_remain_portable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    k = _start(tmp_path)
    try:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(cli, "_kernel", lambda: k)
        file = tmp_path / "my results" / "일지.md"
        file.parent.mkdir()
        file.write_text("evidence", encoding="utf-8")
        assert cli.main(["artifact", "problem-evidence", str(file)]) == 0
        assert k.state().artifacts["problem-evidence"]["path"] == "my results/일지.md"
    finally:
        k.store.close()


@pytest.mark.parametrize("command", [None, "unsafe.cmd", "example.BAT"])
def test_windows_rejects_unsupported_jobs_before_reservation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: str | None
) -> None:
    k = _start(tmp_path)
    try:
        monkeypatch.setattr(cli, "_kernel", lambda: k)
        monkeypatch.setattr(host, "os", SimpleNamespace(name="nt"))
        argv = ["--argv", json.dumps([command])] if command else ["echo test"]
        assert cli.main(["job", "reserve", "1", *argv]) == 1
        assert ("native executable" if command else "--argv") in capsys.readouterr().err
        assert not k.state().jobs
    finally:
        k.store.close()


def test_guard_releases_study_handle_before_return(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    k = Kernel.create(tmp_path, "guard")
    monkeypatch.setattr(Kernel, "open", lambda _: k)
    assert (
        guard.decide({"cwd": str(tmp_path), "tool_name": "Read", "tool_input": {"file_path": "a.md"}})[0]
        == "allow"
    )
    with pytest.raises(sqlite3.ProgrammingError):
        k.store.head()


@pytest.mark.parametrize("name", ["NUL.txt", "A<B", "C:other", "a|b", "test?file", "AUX", "A*B", "tail."])
def test_windows_component_validation(name: str) -> None:
    cleaned = files.windows_name(name)
    assert cleaned != name
    assert files.windows_name(cleaned) == cleaned


def test_windows_task_files_are_scoped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    k = Kernel.create(tmp_path, "uploads")
    try:
        monkeypatch.setattr(checklist, "os", SimpleNamespace(name="nt"))
        for name in ("C:notes.md", "evidence/aux.txt", "paper.txt:extra"):
            with pytest.raises(KernelError, match="study-relative"):
                checklist._path(k, name)
        with pytest.raises(KernelError, match="outside uploads"):
            checklist._path(k, "RESEARCHER-FILES/work.md")
    finally:
        k.store.close()


def test_unsupported_purge_is_never_advertised(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil.rmtree, "avoids_symlink_attacks", False)
    assert not retention.can_purge()


def test_retention_avoids_junctions_and_case_variant_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sub = tmp_path / "junction"
    sub.mkdir()
    original = Path.lstat

    def lstat(path: Path) -> object:
        if path != sub:
            return original(path)
        return SimpleNamespace(
            st_dev=tmp_path.stat().st_dev,
            st_mode=stat.S_IFDIR,
            st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
        )

    with monkeypatch.context() as patch:
        patch.setattr(Path, "lstat", lstat)
        assert retention.is_link(sub)
        with pytest.raises(KernelError, match="Linked or mounted"):
            retention.inventory(tmp_path, study=True)
    (sub / ".Git").mkdir()
    with pytest.raises(KernelError, match="repository"):
        retention.inventory(tmp_path, study=True)


def test_windows_trace_and_package_interpreters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tracing, "os", SimpleNamespace(name="nt"))
    traces = tracing.Traces()
    assert traces.python == traces.environment / "Scripts/python.exe"
    monkeypatch.setattr(have, "os", SimpleNamespace(name="nt"))
    assert have.python_for(["pip", "install", "demo"], tmp_path) == sys.executable
    env = tmp_path / "env with spaces"
    site = env / "Lib/site-packages/demo-1.2.dist-info"
    site.mkdir(parents=True)
    (site / "METADATA").write_text("Metadata-Version: 2.1\nName: demo\nVersion: 1.2\n", encoding="utf-8")
    python = env / "Scripts/python.exe"
    python.parent.mkdir()
    python.touch()  # Metadata lookup must not execute a study's programs.
    command = '"env with spaces/Scripts/PIP.EXE" install demo'
    assert "demo 1.2" in have.check(command, tmp_path)["refuse"]
    assert have.python_for([str(python), "-m", "pip", "install"], tmp_path) == str(python)


def test_windows_chrome_and_edge_discovery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publication, "platform", "win32")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for path in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
        program = tmp_path / path
        program.parent.mkdir(parents=True)
        program.touch()
        assert publication._pdf_browser() == str(program.resolve())


def test_macos_app_browser_discovery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publication, "platform", "darwin")
    monkeypatch.setattr(shutil, "which", lambda _: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    browser = tmp_path / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    monkeypatch.setattr(Path, "is_file", lambda p: p == browser)
    monkeypatch.setattr(publication, "os", SimpleNamespace(X_OK=1, access=lambda p, flags: p == browser))
    assert publication._pdf_browser() == str(browser)
