"""Exercise the two desktop installers against temporary profiles, without a provider account."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

import install
import install_windows as native
import windows_launcher

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("system", ["Darwin", "Windows"])
def test_desktop_check_needs_no_provider_or_git_bash(system: str) -> None:
    with (
        patch("install.platform.system", return_value=system),
        patch("install.posix_python_version", return_value="3.11.0"),
        patch("install.shutil.which", side_effect=lambda p: "/bin/sh" if p == "sh" else None),
        patch("install_windows.windows_executable", return_value=None),
        patch("install_windows.git_bash", return_value=None),
        patch("install.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run,
    ):
        info = install.capabilities()
        assert info["ready_to_install"] and not info["missing"]
        assert info["claude"] is None and info["codex"] is None
        assert not info["claude_registration_available"]
        if system == "Windows":
            with patch.object(sys, "argv", ["install.py", "--check", "--register"]):
                assert install.main() == 2
            run.assert_not_called()
        with patch.object(sys, "argv", ["install.py", "--no-page", "--no-register"]):
            assert install.main() == 0
        assert "--no-page" in run.call_args.args[0] and "--register" not in run.call_args.args[0]


def test_windows_first_install_reopen_and_safe_upgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile = tmp_path / "O'Brien 사용자"
    home = profile / ".adaptive-research-framework"
    programs = profile / "Microsoft/Windows/Start Menu/Programs"
    programs.mkdir(parents=True)
    monkeypatch.setenv("APPDATA", str(profile))
    monkeypatch.setattr(Path, "home", lambda: profile)
    monkeypatch.setattr(native, "git_bash", lambda: None)
    monkeypatch.setattr(native, "windows_executable", lambda name: None)
    with pytest.raises(ValueError, match="Git Bash"):
        native.install(home, register=True, no_page=True)
    assert not home.exists()
    with patch("install_windows.subprocess.run") as run:
        assert native.install(home, register=False, no_page=True) == 0
        run.assert_not_called()
    version = next((home / "versions").iterdir())
    launcher = home / "arf.cmd"
    assert (programs / "Research Framework.cmd").is_file()
    assert (home / "Research Framework.cmd").is_file()
    assert version.name in launcher.read_text(encoding="ascii")
    assert not (home / "registered-claude-version").exists()
    assert not (home / "routing-providers.json").exists()
    old = home / "app"
    old.mkdir()
    for item in (old / "keep.txt", home / "settings.json", home / "routing-providers.json"):
        item.write_bytes(b"preserve")
    assert native.install(home, register=False, no_page=True) == 0
    for item in (old / "keep.txt", home / "settings.json", home / "routing-providers.json"):
        assert item.read_bytes() == b"preserve"
    command = [sys.executable, "-I", str(version / "arf-bin/windows_launcher.py"), "exposure", "template"]
    result = subprocess.run(command, check=True, capture_output=True, cwd=tmp_path, timeout=30)
    assert json.loads(result.stdout)["dimensions"]
    (version / "plugin/bin/arf").write_bytes(b"modified")
    with pytest.raises(FileExistsError, match="Unexpected files"):
        native.install(home, register=False, no_page=True)
    assert (version / "plugin/bin/arf").read_bytes() == b"modified"


def test_windows_never_replaces_an_unrelated_launcher(tmp_path: Path) -> None:
    launcher = tmp_path / "arf.cmd"
    launcher.write_bytes(b"existing application")
    with pytest.raises(FileExistsError, match="unrelated"):
        native.install(tmp_path, register=False, no_page=True)
    assert launcher.read_bytes() == b"existing application"
    assert not (tmp_path / "versions").exists()


def test_windows_registration_must_succeed_for_the_active_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "Windows profile"
    shell = tmp_path / "Git for Windows" / "bash.exe"
    shell.parent.mkdir()
    shell.touch()
    monkeypatch.setenv("ARF_CLAUDE_REGISTERED", "stale")
    monkeypatch.delenv("CLAUDE_CODE_GIT_BASH_PATH", raising=False)
    dest = native.stage(home, shell)
    args = [str(dest / "arf-bin/windows_launcher.py"), "app", "--no-browser"]
    monkeypatch.setattr(windows_launcher, "__file__", args[0])
    monkeypatch.setattr(sys, "argv", args)

    def launch() -> dict[str, str]:
        with patch("windows_launcher.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
            assert windows_launcher.main() == 0
            assert run.call_args.args[0][-2:] == ["app", "--no-browser"]
            return dict(run.call_args.kwargs["env"])

    marker = home / "registered-claude-version"
    assert "ARF_CLAUDE_REGISTERED" not in launch()
    with (
        patch(
            "install_windows.subprocess.run", side_effect=[None, subprocess.CalledProcessError(1, []), None]
        ),
        pytest.raises(subprocess.CalledProcessError),
    ):
        native._register("claude.exe", dest, shell)
    assert not marker.exists()
    with patch("install_windows.subprocess.run") as run:
        native._register("claude.exe", dest, shell)
        assert run.call_args_list[0].args[0][-2:] == ["add", str(dest)]
        assert run.call_args_list[1].args[0][-2:] == ["install", "arf@arf-tools"]
    env = launch()
    assert env["ARF_CLAUDE_REGISTERED"] == dest.name
    assert env["CLAUDE_CODE_GIT_BASH_PATH"] == str(shell)
    assert env["ARF_HOME"] == str(home)
    marker.write_text("0.0.1", encoding="ascii")
    assert "ARF_CLAUDE_REGISTERED" not in launch()


@pytest.mark.skipif(os.name != "posix", reason="uses POSIX sh")
def test_macos_finder_shortcut_and_reinstall(tmp_path: Path) -> None:
    profile = tmp_path / "O'Brien 사용자"
    tools = tmp_path / "tools"
    profile.mkdir()
    tools.mkdir()
    for name, body in [("uname", "echo Darwin"), ("claude", 'touch "$HOME/registered"')]:
        path = tools / name
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
    env = {
        "HOME": str(profile),
        "SHELL": "/bin/zsh",
        "PATH": f"{tools}:{Path(sys.executable).parent}:/usr/bin:/bin",
    }
    home = profile / ".adaptive-research-framework"
    arguments = ["sh", str(ROOT / "install.sh"), "--no-page", "--no-register"]
    subprocess.run(arguments, env=env, check=True, cwd=profile, capture_output=True, timeout=30)
    (home / "keep").write_bytes(b"contents")
    subprocess.run(arguments, env=env, check=True, cwd=profile, capture_output=True, timeout=30)
    assert next(home.glob("previous-app.*/app/plugin/bin/arf")).is_file()
    assert not (profile / "registered").exists()
    assert (profile / ".zshrc").read_text(encoding="utf-8").count(".local/bin") == 1
    shortcut = profile / "Applications/Research Framework.command"
    assert os.access(shortcut, os.X_OK)
    hooks = json.loads((home / "app/plugin/hooks/hooks.json").read_text(encoding="utf-8"))
    assert Path(hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"]).is_absolute()
    launcher = profile / ".local/bin/arf"
    result = subprocess.run(
        [str(launcher), "exposure", "template"],
        env={"HOME": str(profile), "PATH": "/bin"},
        cwd=profile,
        capture_output=True,
        check=True,
        timeout=30,
    )
    assert json.loads(result.stdout)["dimensions"]
    subprocess.run(["sh", str(ROOT / "install.sh"), "--remove"], cwd=profile, env=env, check=True, timeout=30)
    assert not shortcut.exists() and not launcher.exists()
    assert (home / "keep").read_bytes() == b"contents"


def test_windows_discovery_ignores_current_directory_and_non_bash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "extracted release"
    trusted = tmp_path / "Git for Windows"
    for directory in [package, trusted]:
        directory.mkdir()
        (directory / "claude.exe").touch()
    monkeypatch.chdir(package)
    monkeypatch.setenv("PATH", os.pathsep.join((".", str(package), str(trusted))))
    assert native.windows_executable("claude") == str((trusted / "claude.exe").resolve())
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(trusted / "claude.exe"))
    assert native.git_bash() is None
    (trusted / "bash.exe").touch()
    monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(trusted / "bash.exe"))
    assert native.git_bash() == (trusted / "bash.exe").resolve()


def test_windows_registration_restores_previous_version_on_upgrade_failure(tmp_path: Path) -> None:
    versions = tmp_path / "versions"
    previous = versions / "0.23.9"
    (previous / "plugin/bin").mkdir(parents=True)
    (previous / "plugin/bin/arf").touch()
    current = versions / "0.24.0"
    current.mkdir()
    marker = tmp_path / "registered-claude-version"
    marker.write_text(previous.name, encoding="ascii")
    with (
        patch(
            "install_windows.subprocess.run",
            side_effect=[None, None, subprocess.CalledProcessError(1, []), None, None, None],
        ) as run,
        pytest.raises(subprocess.CalledProcessError),
    ):
        native._register("claude.exe", current, tmp_path / "bash.exe")
    assert run.call_args_list[-2].args[0][-2:] == ["add", str(previous)]
    assert marker.read_text(encoding="ascii") == previous.name


@pytest.mark.skipif(os.name != "posix", reason="uses POSIX sh")
def test_posix_install_refuses_to_follow_a_link_at_the_cli_path(tmp_path: Path) -> None:
    unrelated = tmp_path / "other-app"
    unrelated.write_bytes(b"unchanged")
    launcher = tmp_path / ".local/bin/arf"
    launcher.parent.mkdir(parents=True)
    launcher.symlink_to(unrelated)
    env = {"HOME": str(tmp_path), "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin"}
    result = subprocess.run(
        ["sh", str(ROOT / "install.sh"), "--no-register", "--no-page"],
        env=env,
        check=False,
        cwd=tmp_path,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode and b"different launcher" in result.stdout
    assert unrelated.read_bytes() == b"unchanged" and launcher.is_symlink()
    assert not (tmp_path / ".adaptive-research-framework").exists()
