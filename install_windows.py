"""Stage native Windows ARF releases side by side without choosing an assistant."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

SOURCE = Path(__file__).resolve().parent


VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){2}")
STAMP = b"@rem ARF user launcher v1"


def _native(path: Path) -> Path | None:
    if path.is_absolute() and path.suffix.lower() == ".exe":
        try:
            target = path.resolve(strict=True)
            if target.suffix.lower() == ".exe" and target.is_file():
                return target
        except (OSError, RuntimeError, ValueError):
            pass
    return None


def windows_executable(name: str) -> str | None:
    """Only use native executables in absolute paths, never an incidental working directory."""
    paths = [Path(folder.strip('"')) for folder in os.get_exec_path()] + [Path.home() / ".local/bin"]
    if name == "codex":
        codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        paths.append(codex / "packages/standalone/current/bin")
    for folder in paths:
        if folder == Path.cwd():
            continue
        path = _native(folder / f"{name}.exe")
        if path and path.parent != Path.cwd():
            return str(path)
    return None


def git_bash() -> Path | None:
    env = os.environ
    explicit = env.get("CLAUDE_CODE_GIT_BASH_PATH")
    if explicit:
        path = _native(Path(explicit))
        return path if path and path.name.lower() == "bash.exe" else None
    for name, suffix in (
        ("ProgramFiles", "Git"),
        ("ProgramFiles(x86)", "Git"),
        ("LOCALAPPDATA", "Programs/Git"),
    ):
        if name in env:
            path = _native(Path(env[name], suffix, "bin", "bash.exe"))
            if path and path.name.lower() == "bash.exe":
                return path
    git = windows_executable("git")
    if git:
        path = _native(Path(git).parent.parent / "bin" / "bash.exe")
        if path and path.name.lower() == "bash.exe":
            return path
    return None


def _regular(path: Path) -> None:
    """Never publish into a link or junction, including on Python 3.11."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise OSError(f"ARF installation location is a link or reparse point: {path}")


def _replace(path: Path, raw: bytes) -> None:
    _regular(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
        except OSError:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _cmd(relative: str) -> bytes:
    # Keep cmd files ASCII. %~dp0 is resolved by Windows at launch, even for Unicode profile paths.
    wrapper = f'"%~dp0{relative}windows_launcher.py"'
    body = (
        "@echo off\nsetlocal DisableDelayedExpansion\n"
        'set "NoDefaultCurrentDirectoryInExePath=1"\n'
        'for %%P in (py.exe) do set "ARF_LAUNCH=%%~$PATH:P"\n'
        "if not defined ARF_LAUNCH goto python\n"
        f'"%ARF_LAUNCH%" -3 -I {wrapper} %*\n'
        "exit /b %errorlevel%\n"
        ":python\n"
        'for %%P in (python.exe) do set "ARF_LAUNCH=%%~$PATH:P"\n'
        "if not defined ARF_LAUNCH goto missing\n"
        f'"%ARF_LAUNCH%" -I {wrapper} %*\n'
        "exit /b %errorlevel%\n"
        ":missing\n"
        ">&2 echo Install Python 3.11 or later, then run the ARF installer again.\n"
        "exit /b 2\n"
    )
    return STAMP + b"\r\n" + body.replace("\n", "\r\n").encode("ascii")


def _inventory(directory: Path) -> set[Path]:
    files = set()
    for folder, dirs, names in os.walk(directory):
        for name in dirs + names:
            _regular(Path(folder, name))
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            files.add(Path(folder, name).relative_to(directory))
    return files


def stage(home: Path, bash: Path | None) -> Path:
    """Publish a new version directory once. Other installations and records stay in place."""
    metadata = SOURCE / "plugin" / ".claude-plugin" / "plugin.json"
    version: str = json.loads(metadata.read_text(encoding="utf-8"))["version"]
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Invalid ARF release version.")
    parent = home / "versions"
    destination = parent / version
    for path in (home, parent, destination):
        _regular(path)
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    parent.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=parent, prefix="install-arf-") as tmp:
        staged = Path(tmp, "app")
        staged.mkdir()
        for folder in ("plugin", ".claude-plugin"):
            shutil.copytree(SOURCE / folder, staged / folder, ignore=shutil.ignore_patterns("__pycache__"))
        python = Path(sys.executable).resolve()
        config = staged / "plugin" / "hooks" / "hooks.json"
        hooks = json.loads(config.read_text(encoding="utf-8"))
        hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = str(python)
        config.write_text(json.dumps(hooks, indent=2) + "\n", encoding="utf-8", newline="\n")
        bin_dir = staged / "arf-bin"
        bin_dir.mkdir()
        app = destination / "arf-bin" / "windows_launcher.py"
        settings = {"python": str(python), "git_bash": str(bash) if bash else ""}
        (bin_dir / "launcher.json").write_text(json.dumps(settings), encoding="utf-8")
        shutil.copyfile(SOURCE / "windows_launcher.py", bin_dir / "windows_launcher.py")
        (bin_dir / "arf.cmd").write_bytes(_cmd(""))
        launch = f'exec {shlex.quote(python.as_posix())} -I {shlex.quote(app.as_posix())} "$@"'
        (bin_dir / "arf").write_text("#!/bin/sh\n" + launch + "\n", encoding="utf-8", newline="\n")
        if destination.exists():
            # A later --register may add Git Bash. Never reuse a partial or different copy.
            files = _inventory(staged)
            launcher = Path("arf-bin/launcher.json")
            if _inventory(destination) != files or any(
                (destination / path).read_bytes() != (staged / path).read_bytes()
                for path in files - {launcher}
            ):
                raise FileExistsError(
                    f"Unexpected files in {destination}. Preserve that folder and inspect it."
                )
            _replace(destination / launcher, (staged / launcher).read_bytes())
        else:
            staged.rename(destination)
    return destination


def _register(claude: str, destination: Path, bash: Path) -> None:
    """Roll back this installer's own registration when updating fails."""
    marker = destination.parent.parent / "registered-claude-version"
    _regular(marker)
    before = marker.read_text(encoding="ascii").strip() if marker.exists() else ""
    if before and not VERSION.fullmatch(before):
        raise ValueError("Unrecognized Claude registration record. Review the ARF home.")
    remove = [claude, "plugin", "marketplace", "remove", "arf-tools"]
    env = {**os.environ, "CLAUDE_CODE_GIT_BASH_PATH": str(bash)}

    def activate(path: Path) -> None:
        subprocess.run([claude, "plugin", "marketplace", "add", str(path)], check=True, env=env)
        try:
            subprocess.run([claude, "plugin", "install", "arf@arf-tools"], check=True, env=env)
            _replace(marker, path.name.encode("ascii"))
        except (OSError, subprocess.CalledProcessError):
            subprocess.run(remove, check=False, env=env)
            raise

    if before:
        marker.unlink()
        subprocess.run(remove, check=False, env=env)
    try:
        activate(destination)
    except (OSError, subprocess.CalledProcessError):
        old = destination.parent / before
        if before and old != destination and (old / "plugin/bin/arf").is_file():
            activate(old)
            print(f"Restored the previous Claude registration ({before}).")
        raise


def _owned(path: Path) -> None:
    _regular(path)
    if path.exists() and not path.read_bytes().startswith(STAMP + b"\r\n"):
        raise FileExistsError(f"Refusing to replace an unrelated launcher at {path}")


def _shortcut(path: Path, target: str) -> None:
    try:
        _owned(path)
        command = f'@echo off\r\nsetlocal DisableDelayedExpansion\r\n"{target}" app\r\n'
        _replace(path, STAMP + b"\r\n" + command.encode("ascii"))
    except OSError as exc:
        print(f"Optional shortcut unavailable: {exc}")


def install(home: Path, *, register: bool, no_page: bool) -> int:
    bash = git_bash()
    claude = windows_executable("claude")
    if register and (not bash or not claude):
        raise ValueError(
            "Use --register only with native Claude Code and Git Bash. Other providers do not need it."
        )
    home = home.absolute()
    launcher = home / "arf.cmd"
    _regular(home)
    _owned(launcher)
    destination = stage(home, bash)
    if register and claude and bash:
        _register(claude, destination, bash)
    _replace(launcher, _cmd(f"versions\\{destination.name}\\arf-bin\\"))
    _shortcut(home / "Research Framework.cmd", "%~dp0arf.cmd")
    appdata = os.environ.get("APPDATA")
    if appdata and Path(appdata).is_absolute() and home == Path.home() / ".adaptive-research-framework":
        programs = Path(appdata) / "Microsoft/Windows/Start Menu/Programs"
        if programs.is_dir():
            _shortcut(
                programs / "Research Framework.cmd", r"%USERPROFILE%\.adaptive-research-framework\arf.cmd"
            )
    print(f"ARF {destination.name} installed. Reopen with Research Framework.cmd or PowerShell:")
    print("    & '" + str(launcher).replace("'", "''") + "' app")
    print("On first use, choose your assistant and model in Settings. Keep the console open.")
    if not register:
        print("To use Claude Code, install Git Bash and Claude Code, then rerun Install-ARF.cmd --register.")
    if not no_page and sys.stdin.isatty() and sys.stdout.isatty():
        return subprocess.run(
            [sys.executable, "-I", str(destination / "arf-bin/windows_launcher.py"), "app"], check=False
        ).returncode
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", action="store_true", help="also register the plugin with Claude Code")
    parser.add_argument("--no-page", action="store_true", help="install without opening a page")
    args = parser.parse_args()
    if os.name != "nt" or sys.version_info < (3, 11):
        parser.error("use Python 3.11+ on native Windows, or sh install.sh on Linux/macOS")
    home = Path(os.environ.get("ARF_HOME") or Path.home() / ".adaptive-research-framework")
    try:
        return install(home, register=args.register, no_page=args.no_page)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ARF installation stopped. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
