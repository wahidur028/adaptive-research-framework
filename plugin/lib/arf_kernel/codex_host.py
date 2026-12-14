"""Find the same local Codex executable for Settings, setup, and study turns."""

from __future__ import annotations

import os
import platform
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

from . import home, host

RELEASE = "0.174.0"
SETUP = 'Open Settings, choose Codex under Research assistant and model, then select "Set up Codex".'
LOGIN = "arf codex login"
if platform.system() == "Windows":
    SETUP = "Install the native Codex CLI (codex.exe), then restart Research Framework."
    LOGIN = r'& "$HOME\.adaptive-research-framework\arf.cmd" codex login'
    if home.home() != Path.home() / ".adaptive-research-framework":
        LOGIN = r'& "$env:ARF_HOME\arf.cmd" codex login'
elif platform.system() == "Darwin":
    SETUP = "Install the Codex CLI on your Mac, then restart Research Framework."
MISSING = f"Research Framework could not find Codex. {SETUP}"
LINUX_TARGETS = {
    "x86_64": "x86_64-unknown-linux-musl",
    "amd64": "x86_64-unknown-linux-musl",
    "aarch64": "aarch64-unknown-linux-musl",
    "arm64": "aarch64-unknown-linux-musl",
}
Program = str | Callable[[], str | None]


class Unavailable(OSError):
    pass


def target() -> str | None:
    return LINUX_TARGETS.get(platform.machine().lower()) if platform.system() == "Linux" else None


def folder() -> Path:
    return (home.home() / "hosts" / "codex").absolute()


def _executable(path: Path) -> bool:
    return path.is_absolute() and path.is_file() and os.access(path, os.X_OK)


def managed() -> str | None:
    if not target():
        return None
    try:
        active = (folder() / "active").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-[0-9a-f]{32}", active):
        return None
    program = folder() / active / "bin" / "codex"
    return str(program) if _executable(program) else None


def _known_paths() -> Iterator[Path]:
    user = Path.home()
    standalone = Path(os.environ.get("CODEX_HOME") or user / ".codex") / "packages" / "standalone"
    yield user / ".local/bin/codex"
    yield standalone / "current/bin/codex"
    if platform.system() == "Darwin":
        yield Path("/opt/homebrew/bin/codex")
        yield Path("/usr/local/bin/codex")
    yield user / ".npm-global/bin/codex"
    yield user / ".volta/bin/codex"
    yield user / ".asdf/shims/codex"
    nvm = Path(os.environ.get("NVM_DIR") or user / ".nvm") / "versions/node"
    try:
        versions = [entry for entry in nvm.iterdir() if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", entry.name)]
    except OSError:
        return
    for entry in sorted(versions, key=lambda item: tuple(map(int, item.name[1:].split("."))), reverse=True):
        yield entry / "bin/codex"


def find(which: Callable[[str], str | None] = shutil.which) -> str | None:
    if platform.system() == "Windows":
        config = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        return host.windows_provider("codex", which, [config / "packages/standalone/current/bin/codex.exe"])
    on_path = which("codex")
    if platform.system() not in ("Linux", "Darwin"):
        return on_path
    # Choosing setup in Settings selects this verified private install. A broken PATH entry
    # cannot shadow it. Running the ARF installer alone does not create a private install.
    if private := managed():
        return private
    if on_path and Path(on_path).is_absolute():
        return on_path
    recorded = home.setting("codex_executable")
    if recorded and _executable(Path(recorded)):
        return recorded
    return next((str(path) for path in _known_paths() if _executable(path)), None)


def require(program: Program) -> str:
    path = program() if callable(program) else program
    if platform.system() == "Windows":
        path = find() if path in ("codex", "codex.exe") else host.native_exe(path)
    elif platform.system() == "Darwin" and path == "codex":
        path = find()
    if not path:
        raise Unavailable(MISSING)
    return path


def remember() -> None:
    """Capture the install terminal's discovery for the desktop app, without changing preferences."""
    if platform.system() not in ("Linux", "Darwin"):
        return
    codex = shutil.which("codex")
    if not codex or not _executable(Path(codex)):
        return
    node = shutil.which("node")
    home.set_settings(
        {
            "codex_executable": codex,
            "codex_node": node if node and _executable(Path(node)) else "",
        }
    )


def environment(program: str) -> dict[str, str] | None:
    """An npm launcher may need its Node next to it even when the desktop PATH omits it."""
    path = Path(program)
    if not path.is_absolute():
        return None
    try:
        with path.open("rb") as stream:
            header = stream.read(128).split(b"\n", 1)[0]
    except OSError:
        return None
    if not header.startswith(b"#!") or not re.search(rb"\bnode\b", header):
        return None
    node = path.with_name("node")
    recorded = home.setting("codex_node") if program == home.setting("codex_executable") else ""
    if not _executable(node) and recorded:
        node = Path(recorded)
    if not _executable(node):
        return None
    return {**os.environ, "PATH": os.pathsep.join((str(node.parent), os.environ.get("PATH", os.defpath)))}
