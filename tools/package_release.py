"""Build the Linux, Windows and macOS archives from one checked ARF source tree."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import tarfile
import tomllib
import zipfile
from pathlib import Path

from release_check import ROOT, static_problems

SOURCE_FOLDERS = (".claude-plugin", "docs", "evals", "plugin", "src", "tests", "tools")
SOURCE_FILES = (
    ".gitignore",
    "CHANGELOG.md",
    "README.md",
    "START_HERE.md",
    "THIRD_PARTY_NOTICES.md",
    "install.py",
    "install.sh",
    "install_windows.py",
    "pyproject.toml",
    "windows_launcher.py",
)
EXECUTABLES = {"install.sh", "plugin/bin/arf", "tests/fakes/claude", "tests/fakes/codex"}

WINDOWS_LAUNCHER = r"""@echo off
setlocal DisableDelayedExpansion
set "NoDefaultCurrentDirectoryInExePath=1"
for %%P in (py.exe) do set "ARF_LAUNCH=%%~$PATH:P"
if not defined ARF_LAUNCH goto use_python
"%ARF_LAUNCH%" -3 -IB "%~dp0install.py" %*
goto finished
:use_python
for %%P in (python.exe) do set "ARF_LAUNCH=%%~$PATH:P"
if not defined ARF_LAUNCH goto missing
"%ARF_LAUNCH%" -IB "%~dp0install.py" %*
:finished
set "ARF_RESULT=%ERRORLEVEL%"
if "%ARF_RESULT%"=="0" exit /b 0
goto failed
:missing
>&2 echo Install Python 3.11 or later, then run this launcher again.
set "ARF_RESULT=2"
:failed
if "%~1"=="" pause
exit /b %ARF_RESULT%
"""

MAC_PATH = """# Finder launches with a smaller PATH than a login shell.
if ! command -v python3 >/dev/null 2>&1 || [ "$(command -v python3)" = /usr/bin/python3 ]; then
    PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"
fi
PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
export PATH
"""

PLATFORMS = {
    "linux": ("Linux", "tar.gz", "install-linux.sh", "sh ./install-linux.sh", ""),
    "windows": ("Windows", "zip", "Install-ARF.cmd", r".\Install-ARF.cmd", ""),
    "macos": ("macOS", "zip", "Install-ARF.command", "sh ./Install-ARF.command", ""),
}


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def source_files() -> dict[str, tuple[bytes, int]]:
    files = [ROOT / name for name in SOURCE_FILES]
    for folder in SOURCE_FOLDERS:
        for directory, dirs, names in os.walk(ROOT / folder):
            dirs[:] = [name for name in dirs if name not in {"node_modules", "__pycache__"}]
            files.extend(Path(directory, name) for name in names if Path(directory, name).is_file())
    result = {}
    spellings = set()
    for path in sorted(files):
        name = path.relative_to(ROOT).as_posix()
        if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_symlink() or name.casefold() in spellings:
            raise ValueError(f"nonportable release file {name}")
        spellings.add(name.casefold())
        result[name] = (path.read_bytes(), 0o755 if name in EXECUTABLES else 0o644)
    return result


def launcher_for(target: str) -> tuple[bytes, int]:
    if target == "windows":
        return WINDOWS_LAUNCHER.replace("\n", "\r\n").encode("ascii"), 0o644
    system = "Linux" if target == "linux" else "Darwin"
    script = f"""#!/bin/sh
set -eu
if [ "$(uname -s)" != "{system}" ]; then
    printf '%s\\n' 'This launcher is for {PLATFORMS[target][0]}. Use install.py to detect your host.' >&2
    exit 2
fi
{MAC_PATH if target == "macos" else ""}if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\\n' 'Install Python 3.11 or later, then run this launcher again.' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -IB "$here/install.py" "$@"
"""
    return script.encode("utf-8"), 0o755


def platform_readme(target: str) -> bytes:
    label, _, _, entry, _ = PLATFORMS[target]
    if target == "windows":
        terminal = "PowerShell"
        start = r'& "$HOME\.adaptive-research-framework\arf.cmd" app'
        note = (
            "Use Python 3.13 or newer for a new Windows setup. For Single model with Claude Code, "
            "install native Claude Code and Git Bash first. Add `--register` to the install command. "
            "Other providers need no Claude registration."
        )
    else:
        terminal = "Terminal"
        start = '"$HOME/.local/bin/arf" app'
        note = (
            "If Claude Code is present, installation also registers its ARF plugin. "
            "Add `--no-register` to skip that integration."
        )
    return f"""# ARF for {label}

Install Python 3.11 or newer. {note}

Extract the whole archive. Open {terminal} in the folder containing this file.
Run the check first. Continue only if `ready_to_install` is true.

```text
{entry} --check
{entry}
```

Keep the console open while using the browser. You can install without opening
the page by adding `--no-page`. To open ARF again, use Research Framework or run

```text
{start}
```

On first launch, choose a provider and model in **Settings**. No model is selected for you.
See [Desktop setup](docs/DESKTOP.md) for provider requirements and validation limits.
See [Start here](START_HERE.md) for your first study.
""".encode()


def write_archive(path: Path, version: str, files: dict[str, tuple[bytes, int]]) -> None:
    root = f"arf-{version}"
    if path.suffix == ".zip":
        with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, (content, mode) in sorted(files.items()):
                info = zipfile.ZipInfo(f"{root}/{name}")
                info.create_system = 3
                info.external_attr = (0o100000 | mode) << 16
                archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
        return
    with (
        path.open("xb") as handle,
        gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as archive,
    ):
        for name, (content, mode) in sorted(files.items()):
            info = tarfile.TarInfo(f"{root}/{name}")
            info.mode = mode
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for the release archives")
    parser.add_argument("--target", choices=PLATFORMS, help="build just one platform archive")
    args = parser.parse_args()
    if problems := static_problems():
        parser.error("; ".join(problems))
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    paths = {
        target: args.output / f"arf-{version}-{target}.{platform[1]}"
        for target, platform in PLATFORMS.items()
        if not args.target or target == args.target
    }
    if existing := [str(path) for path in paths.values() if path.exists()]:
        parser.error(f"archives already exist: {', '.join(existing)}")
    args.output.mkdir(parents=True, exist_ok=True)
    shared = source_files()
    for target, path in paths.items():
        launcher = PLATFORMS[target][2]
        files = {**shared, launcher: launcher_for(target), "PLATFORM.md": (platform_readme(target), 0o644)}
        manifest = {
            "version": version,
            "target": target,
            "launcher": launcher,
            "files": {name: digest(content) for name, (content, _) in sorted(files.items())},
        }
        files["PACKAGE-MANIFEST.json"] = ((json.dumps(manifest, indent=2) + "\n").encode("utf-8"), 0o644)
        write_archive(path, version, files)
        print(f"{path.resolve()}  {digest(path.read_bytes())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
