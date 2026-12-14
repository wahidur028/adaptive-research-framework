"""Select the ARF installer for the current host and check its local prerequisites."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    # The desktop launchers use isolated mode. Only load our own sibling installer.
    sys.path.insert(0, str(ROOT))


def posix_python_version() -> str | None:
    """Inspect the python3 that the installed launcher and hook will actually use."""
    python = shutil.which("python3")
    if not python:
        return None
    if Path(python).resolve() == Path(sys.executable).resolve():
        return platform.python_version()
    try:
        result = subprocess.run(
            [python, "-c", "import platform; print(platform.python_version())"],
            capture_output=True,
            encoding="utf-8",
            timeout=5,
            check=True,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


def capabilities() -> dict[str, Any]:
    system = platform.system()
    supported = system in ("Linux", "Darwin", "Windows")
    missing = []
    shell: str | None = None
    if not supported:
        missing.append("a Linux, macOS, or native Windows host")
    python_version: str | None = platform.python_version()
    if system == "Windows":
        from install_windows import git_bash, windows_executable

        claude = windows_executable("claude")
        codex = windows_executable("codex")
        git = windows_executable("git")
        bash = git_bash()
        shell = str(bash) if bash else None
    else:
        claude = shutil.which("claude")
        codex = shutil.which("codex")
        git = shutil.which("git")
    if supported and system != "Windows":
        python_version = posix_python_version()
        shell = shutil.which("sh")
        if not shell:
            missing.append("a POSIX sh")
    try:
        compatible_python = python_version is not None and tuple(
            map(int, python_version.split(".", 2)[:2])
        ) >= (3, 11)
    except ValueError:
        compatible_python = False
    if not compatible_python:
        missing.append(
            "Python 3.11 or later" if system == "Windows" else "Python 3.11 or later as python3 on PATH"
        )
    return {
        "system": system,
        "architecture": platform.machine(),
        "python": python_version,
        "claude": claude,
        "codex": codex,
        "shell": shell,
        "git": git,
        "ready_to_install": not missing,
        "missing": missing,
        "claude_registration_available": bool(claude and shell),
        "signed_in_host": "unverified",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report local prerequisites without installing")
    parser.add_argument("--no-page", action="store_true", help="install without opening the local page")
    registration = parser.add_mutually_exclusive_group()
    registration.add_argument(
        "--register", action="store_true", help="on Windows, register the staged Claude Code plugin"
    )
    registration.add_argument(
        "--no-register", action="store_true", help="skip optional Claude Code plugin registration"
    )
    args = parser.parse_args()
    check = capabilities()
    if args.register and check["system"] == "Windows" and not check["claude_registration_available"]:
        check["missing"].append("Claude Code and Git Bash are required for --register")
        check["ready_to_install"] = False
    if args.check or not check["ready_to_install"]:
        print(json.dumps(check, indent=2))
        return 0 if check["ready_to_install"] else 2
    if check["system"] == "Windows":
        command = [sys.executable, "-I", str(ROOT / "install_windows.py")]
        if args.register:
            command.append("--register")
        if args.no_page:
            command.append("--no-page")
    else:
        command = [check["shell"], str(ROOT / "install.sh")]
        if args.no_page:
            command.append("--no-page")
        if args.no_register:
            command.append("--no-register")
    return subprocess.run(command, cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
