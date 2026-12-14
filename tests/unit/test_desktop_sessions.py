"""Desktop provider discovery and stdio regressions. No real account or model is used."""

from __future__ import annotations

import io
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from arf_kernel import __version__, assistants, codex_host, codex_rpc, codex_session, sessions


@pytest.fixture
def windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / ".codex"))
    monkeypatch.delenv("CLAUDE_CODE_GIT_BASH_PATH", raising=False)
    monkeypatch.delenv("ARF_CLAUDE_REGISTERED", raising=False)
    folder = tmp_path / "Program Files 한글"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


def test_windows_only_finds_native_clis(windows: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    study = windows.parent / "study"
    study.mkdir()
    monkeypatch.chdir(study)
    monkeypatch.setenv("PATH", os.pathsep.join((".", str(study), str(windows))))
    for name in ("claude", "codex"):
        (study / f"{name}.exe").touch()
        (windows / f"{name}.cmd").touch()
    assert not codex_host.target()
    assert not codex_host.find()
    assert not assistants.claude_program()
    with pytest.raises(codex_host.Unavailable):
        codex_rpc.AppServer(str(windows / "codex.cmd"), study)
    with pytest.raises(assistants.ClaudeUnavailable):
        assistants._claude_catalog(str(windows / "claude.cmd"))
    with pytest.raises(codex_host.Unavailable):
        codex_host.require("./codex.exe")
    for name in ("claude", "codex"):
        (windows / f"{name}.exe").touch()
    assert codex_host.find() == str((windows / "codex.exe").resolve())
    assert assistants.claude_program() == str((windows / "claude.exe").resolve())


def test_windows_finds_standalone_without_path(windows: Path) -> None:
    standalone = windows.parent / ".codex/packages/standalone/current/bin/codex.exe"
    claude = windows.parent / ".local/bin/claude.exe"
    for path in (standalone, claude):
        path.parent.mkdir(parents=True)
        path.touch()
    assert codex_host.require("codex") == str(standalone.resolve())
    assert assistants.require_claude("claude") == str(claude.resolve())


def test_windows_single_claude_requires_current_enabled_plugin(
    windows: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = windows / "claude.exe"
    claude.touch()
    assert "--register" in sessions.LiveTest("claude").first_step()["detail"]
    monkeypatch.setenv("ARF_CLAUDE_REGISTERED", __version__)
    with pytest.raises(assistants.ClaudeUnavailable):
        sessions._session_program("claude", str(windows))
    bash = windows / "bash.exe"
    bash.touch()
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(bash))
    listing = f"Installed plugins:\n\n  ❯ arf@arf-tools\n    Version: {__version__}\n    Status: ✔ enabled\n"
    output = listing

    def plugin(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args == [str(claude.resolve()), "plugin", "list"]
        assert kwargs["cwd"] == str(windows)
        assert kwargs["encoding"] == "utf-8"
        return subprocess.CompletedProcess(args, 0, output)

    monkeypatch.setattr(subprocess, "run", plugin)
    cmd = sessions.command(sessions._session_program("claude", str(windows)), "test", model="sonnet")
    assert cmd[:2] == [str(claude.resolve()), "-p"]
    assert "--model" in cmd and cmd[-2:] == ["--resume", "test"]
    for rejected in (
        "",
        listing.replace(__version__, "0.0.1"),
        listing.replace("enabled", "disabled"),
        listing.replace("arf@arf-tools", "other-arf@arf-tools"),
        listing.replace("enabled", "disabled") + "\n" + listing,
        listing + "\n" + listing.replace("enabled", "disabled"),
    ):
        output = rejected
        with pytest.raises(assistants.ClaudeUnavailable):
            sessions._session_program("claude", str(windows))


def test_codex_stdio_sign_in_and_read_only_settings(windows: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exe = windows / "codex.exe"
    exe.touch()
    # Exercise actual pipes, buffering, CRLF, Unicode and process cleanup on the OS running pytest.
    script = """
import json, sys
for wire in sys.stdin.buffer:
    packet = json.loads(wire)
    if 'id' not in packet:
        continue
    responses = {'initialize': {}, 'account/read': {'requiresOpenaiAuth': True, 'account': None},
                 'model/list': {'data': [{'model':'test', 'displayName':'테스트'}]}}
    out = {'id':packet['id'], 'result':responses[packet['method']]}
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode('utf-8') + bytes([13,10]))
    sys.stdout.buffer.flush()
"""
    real_popen = subprocess.Popen

    def launch(args: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        assert args[:2] == [str(exe.resolve()), "app-server"]
        assert "features.shell_tool=false" in args and "features.plugins=false" in args
        return real_popen([sys.executable, "-I", "-c", script], **kwargs)

    monkeypatch.setattr(subprocess, "Popen", launch)
    models, issue = assistants._codex_catalog("codex")
    assert models[0][0] == "test" and codex_host.LOGIN in issue
    with codex_rpc.AppServer("codex") as server:
        with pytest.raises(codex_rpc.ProtocolError) as caught:
            codex_session._thread(server, windows, "research-lead", None, "test")
        assert codex_host.LOGIN in str(caught.value)
    assert server.proc.poll() is not None


def test_codex_study_identity_requires_same_absolute_directory(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    assert codex_session._same_study(str(root), root)
    assert not codex_session._same_study(".", root)
    assert not codex_session._same_study(str(root.parent), root)
    assert not codex_session._same_study(None, root)
    if os.name == "nt" and not str(root).startswith("\\\\"):
        assert codex_session._same_study("\\\\?\\" + str(root), root)


def test_stop_during_claude_preflight_never_starts_the_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chats = sessions.Chats("claude")
    path = str(tmp_path)
    chats._running[path] = None

    def preflight(*args: Any, **kwargs: Any) -> str:
        chats.stop(path)
        return "mock"

    monkeypatch.setattr(sessions, "_session_program", preflight)
    monkeypatch.setattr(chats, "_add", lambda _, rows: False)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("session started after stop"))
    assert chats._session(path, "test", None, assistants.Choice("claude", "")) == (False, True, False)


def test_positive_windows_termination_is_not_reported_as_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chats = sessions.Chats("claude")
    path = str(tmp_path)
    monkeypatch.setattr(sessions, "_session_program", lambda *a, **kw: "mock")
    notes: list[dict[str, str]] = []
    monkeypatch.setattr(chats, "_add", lambda _, rows: notes.extend(rows))

    class Worker:
        stdin = io.StringIO()
        stdout = io.StringIO()

        def terminate(self) -> None:
            raise ProcessLookupError("already finished")

        def wait(self) -> int:
            chats.stop(path)
            return 1

    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: Worker())
    assert chats._session(path, "test", None, assistants.Choice("claude", "")) == (False, True, False)
    assert notes == [{"who": "note", "text": "You stopped the session."}]


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable mode bits")
def test_mac_finder_path_does_not_need_linux_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("PATH", "")
    local = tmp_path / ".local/bin"
    local.mkdir(parents=True)
    for name in ("claude", "codex"):
        (local / name).touch(mode=0o700)
    assert not codex_host.target()
    assert codex_host.require("codex") == str(local / "codex")
    assert assistants.require_claude("claude") == str(local / "claude")
    other = tmp_path / "shell tools"
    other.mkdir()
    (other / "codex").touch(mode=0o700)
    monkeypatch.setenv("PATH", str(other))
    codex_host.remember()
    monkeypatch.setenv("PATH", "")
    assert codex_host.find() == str(other / "codex")
