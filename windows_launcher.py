"""Launch the installed Windows workspace with its pinned interpreter and optional Claude hook."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path


def main() -> int:
    folder = Path(__file__).resolve().parent
    home = folder.parents[2]
    settings = json.loads((folder / "launcher.json").read_text(encoding="utf-8"))
    env = {
        **os.environ,
        "ARF_HOME": str(home),
        "PATH": str(folder) + os.pathsep + os.environ.get("PATH", ""),
    }
    # Never inherit another version's approval from a parent process.
    env.pop("ARF_CLAUDE_REGISTERED", None)
    bash = Path(env.get("CLAUDE_CODE_GIT_BASH_PATH") or settings.get("git_bash") or "")
    if bash.is_absolute() and bash.name.lower() == "bash.exe" and bash.is_file():
        env["CLAUDE_CODE_GIT_BASH_PATH"] = str(bash)
        marker = home / "registered-claude-version"
        try:
            info = marker.lstat()
            if (
                stat.S_ISREG(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and info.st_nlink == 1
                and info.st_size < 64
                and marker.read_text(encoding="ascii").strip() == folder.parent.name
            ):
                env["ARF_CLAUDE_REGISTERED"] = folder.parent.name
        except (OSError, UnicodeError):
            pass
    python = Path(settings["python"])
    if not python.is_absolute() or not python.is_file():
        print(
            "The Python used for this installation is missing. Reinstall ARF with Python 3.11+.",
            file=sys.stderr,
        )
        return 1
    try:
        return subprocess.run(
            [str(python), "-I", "-X", "utf8", str(folder.parent / "plugin" / "bin" / "arf"), *sys.argv[1:]],
            env=env,
            check=False,
        ).returncode
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
