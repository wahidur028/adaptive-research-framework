"""Headless provider transports, with native child processes and no real CLI or credentials."""

from __future__ import annotations

import os
import shutil
import sys
import threading
import time
from contextlib import AbstractContextManager
from pathlib import Path

import pytest
from test_routing_core_claude import _MODEL, _TOOL
from test_routing_core_claude import _STUB as CLAUDE_STUB
from test_routing_core_codex import _STUB as CODEX_STUB

from arf_kernel import windows_access
from arf_kernel.routing import claude, codex
from arf_kernel.routing import worker_process as pipe
from arf_kernel.routing.models import Hold, Outcome, Target, WorkRequest


@pytest.mark.parametrize("provider", ["claude", "codex"])
def test_desktop_exchange(provider: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reuse protocol fixtures without shell scripts, shebangs or executable bits."""
    native_launch = pipe.launch
    fake = tmp_path / "mock provider – isolated.py"
    if provider == "claude":
        fixture = CLAUDE_STUB.replace("plugins.stat().st_mode & 0o777 == 0o700", "plugins.is_dir()")
        (tmp_path / "fixture.json").write_text('{"mode":"exchange"}', encoding="utf-8")
        model, prompt, tool_result, answer = _MODEL, "sensitive request", "test checkpoint", "Summary"
        worker: claude.ClaudeWorker | codex.CodexWorker = claude.ClaudeWorker(sys.executable, timeout=8)
    else:
        fixture = CODEX_STUB
        model, prompt, tool_result, answer = "test-model", "private prompt", "role result", "Verified report"
        worker = codex.CodexWorker(sys.executable, timeout=8)
    fake.write_text(fixture, encoding="utf-8")

    def launch(
        args: list[str], directory: Path, env: dict[str, str], *, source: int | None = None
    ) -> AbstractContextManager[pipe.Worker]:
        assert Path(args[0]).samefile(sys.executable) and prompt not in str(args)
        return native_launch(
            [args[0], "-I", "-S", "-X", "utf8", str(fake), *args[1:]], directory, env, source=source
        )

    monkeypatch.setattr(pipe, "_THREADED_IO", True)
    monkeypatch.setattr(pipe, "launch", launch)
    monkeypatch.setattr(claude, "_managed_settings", lambda: False)
    for key in (
        "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "OPENAI_API_KEY",
        "CODEX_API_KEY",
        "NODE_OPTIONS",
    ):
        monkeypatch.setenv(key, "do-not-forward")
    worker.binding = worker.discover_account()
    assert worker.binding and "@" not in worker.binding
    calls: list[str] = []
    owner = threading.get_ident()

    def tool(name: str, arguments: dict[str, object]) -> tuple[bool, str]:
        assert threading.get_ident() == owner
        assert arguments == {"args": ["status"]}
        calls.append(name)
        return True, tool_result

    request = WorkRequest(
        Target(provider, model), "research-team", "role instructions", prompt, (_TOOL,), tool, lambda: None
    )
    assert worker(request) == Outcome(answer, model, provider)
    assert calls == ["arf_command"]
    folders = (
        (tmp_path / ("calls" if provider == "claude" else "cwd")).read_text(encoding="utf-8").splitlines()
    )
    assert folders and all(not Path(folder).exists() for folder in folders)


@pytest.mark.parametrize("writing", [False, True])
def test_cancel_blocked_pipe(writing: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pipe, "_THREADED_IO", True)
    owner = threading.get_ident()
    # A grandchild also keeps both pipes open. If only the direct child
    # dies, a blocked read/write cannot finish within the test deadline.
    script = (
        "import subprocess,sys,time;"
        "subprocess.Popen([sys.executable,'-I','-S','-c','import time; time.sleep(15)']);"
        "print('ready',flush=True);time.sleep(15)"
    )
    args = [sys.executable, "-I", "-S", "-c", script]
    with pytest.raises(Hold, match="cancelled"), pipe.launch(args, tmp_path, {}) as worker:
        deadline = time.monotonic() + 8

        def interval() -> float:
            assert threading.get_ident() == owner
            if time.monotonic() >= deadline:
                raise Hold("cancelled")
            return 0.02

        assert worker.read(interval).strip() == b"ready"
        started = time.monotonic()
        deadline = started + 0.1
        if writing:
            worker.write(memoryview(bytes(2**20)), interval)
        else:
            worker.read(interval)
    assert worker.proc.poll() is not None
    assert time.monotonic() - started < 5


def test_private_directory_identity(tmp_path: Path) -> None:
    expected = str(tmp_path.resolve())
    assert pipe.same_directory(expected, expected)
    assert not pipe.same_directory(None, expected)
    assert not pipe.same_directory(str(tmp_path.parent), expected)
    assert not pipe.same_directory(str(tmp_path / "other" / ".."), expected)
    if os.name == "nt":
        assert pipe.same_directory("\\\\?\\" + expected, expected)
        assert pipe.same_directory(expected.replace("\\", "/"), expected)
        assert not pipe.same_directory(r"\\other\share", expected)


def test_reject_shell_shims_and_relative_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _: "codex")
    with pytest.raises(Hold):
        pipe.executable("codex", "codex")
    if os.name == "nt":
        for suffix in (".cmd", ".ps1", ".bat"):
            program = str(tmp_path / ("claude" + suffix))
            monkeypatch.setattr(shutil, "which", str)
            with pytest.raises(Hold):
                pipe.executable(program, "claude")


def test_policy_paths_checked_before_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    assert tmp_path / "managed-settings.json" in set(claude._policy_paths())
    if sys.platform == "darwin":
        assert Path("/Library/Managed Preferences/com.anthropic.claudecode.plist") in set(
            claude._policy_paths()
        )
    (tmp_path / "managed-settings.d").mkdir()
    with pytest.raises(claude.ClaudeWorkerError, match="Managed Claude"):
        claude.ClaudeWorker(sys.executable).discover_account()


def test_windows_environment_scoped_by_provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "Windows"
    bash = tmp_path / "Git" / "bin" / "bash.exe"
    bash.parent.mkdir(parents=True)
    bash.touch()
    monkeypatch.setenv("SystemRoot", str(root))
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(bash))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    monkeypatch.setenv("CODEX_API_KEY", "secret")
    monkeypatch.setenv("NODE_OPTIONS", "secret")
    directory = str(tmp_path / "private")
    env = pipe._windows_env({"CLAUDE_CODE_PLUGIN_CACHE_DIR": directory}, directory)
    assert env["CLAUDE_CODE_GIT_BASH_PATH"] == str(bash)
    assert env["TMP"] == env["TEMP"] == env["TMPDIR"] == directory
    assert env["PATH"] == os.pathsep.join((str(root / "System32"), str(root)))
    assert not {"ARF_HOME", "NODE_OPTIONS", "ANTHROPIC_API_KEY", "CODEX_API_KEY"} & env.keys()
    assert "CLAUDE_CODE_GIT_BASH_PATH" not in pipe._windows_env({}, directory)
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", "bash.exe")
    env = pipe._windows_env({"CLAUDE_CODE_PLUGIN_CACHE_DIR": directory}, directory)
    assert "CLAUDE_CODE_GIT_BASH_PATH" not in env


def test_insecure_temporary_directory_has_a_distinct_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def reject(path: Path) -> None:
        assert path == tmp_path
        raise Hold("Approvals")

    monkeypatch.setattr(windows_access, "require_private", reject)
    with monkeypatch.context() as override:
        override.setattr(sys, "platform", "win32")
        with pytest.raises(Hold, match="TEMP") as caught:
            pipe.workspace(str(tmp_path))
    assert "Approvals" not in str(caught.value)
