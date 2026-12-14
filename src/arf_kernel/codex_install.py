"""Optional, checked installation of OpenAI's native Linux Codex package."""

from __future__ import annotations

import hashlib
import http.client
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.request import urlopen

from . import assistants, codex_host
from .codex_rpc import ProtocolError
from .files import atomic_text, file_updates

EXPANDED_LIMIT = 650 * 1024**2
COPY_SIZE = 1024**2


class InstallError(Exception):
    pass


@dataclass(frozen=True)
class Bundle:
    size: int
    sha256: str


# From the official openai/codex rust-v0.174.0 release asset metadata.
BUNDLES = {
    "x86_64-unknown-linux-musl": Bundle(
        187_892_105, "c354d08714521549f1b7f68de00c1eceab1672ef621f421e803ba056a7a51013"
    ),
    "aarch64-unknown-linux-musl": Bundle(
        189_665_556, "9f1bb312a958178ac3e08a1cadb39a9f1a7eaa8db49de69108e53c4500a5e90a"
    ),
}


def _download(asset: str, bundle: Bundle, destination: Path) -> None:
    release = codex_host.RELEASE
    urls = (
        f"https://releases.openai.com/codex/releases/{release}/{asset}",
        f"https://github.com/openai/codex/releases/download/rust-v{release}/{asset}",
    )
    for url in urls:
        digest = hashlib.sha256()
        remaining = bundle.size
        deadline = time.monotonic() + 480
        try:
            with urlopen(url, timeout=25) as response, destination.open("wb") as out:
                while block := response.read(min(COPY_SIZE, remaining + 1)):
                    remaining -= len(block)
                    if remaining < 0 or time.monotonic() > deadline:
                        raise InstallError("The Codex download took too long or had an unexpected size.")
                    digest.update(block)
                    out.write(block)
            if remaining or digest.hexdigest() != bundle.sha256:
                raise InstallError("The Codex download did not pass its integrity check. Try again.")
            return
        except (TimeoutError, URLError, http.client.HTTPException):
            continue
    raise InstallError("Could not download Codex. Check your internet connection, then try again.")


def _unpack(archive: Path, root: Path) -> None:
    total = 0
    with tarfile.open(archive, "r|gz") as package:
        for count, item in enumerate(package):
            name = PurePosixPath(item.name)
            if (
                count >= 1000
                or not name.parts
                or name.is_absolute()
                or ".." in name.parts
                or not (item.isdir() or item.isfile())
            ):
                raise InstallError("The Codex package contains an invalid file.")
            output = root.joinpath(*name.parts)
            if item.isdir():
                output.mkdir(parents=True, exist_ok=True)
                continue
            total += item.size
            if total > EXPANDED_LIMIT:
                raise InstallError("The Codex package is larger than expected.")
            output.parent.mkdir(parents=True, exist_ok=True)
            source = package.extractfile(item)
            if source is None:
                raise InstallError("A file in the Codex package could not be read.")
            with source, output.open("xb") as destination:
                shutil.copyfileobj(source, destination, COPY_SIZE)
            output.chmod(0o700 if item.mode & 0o111 else 0o600)


def _check(program: str) -> None:
    try:
        version = subprocess.run(
            [program, "--version"],
            cwd=Path.home(),
            capture_output=True,
            timeout=10,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout.split()
        if version[:2] != ["codex-cli", codex_host.RELEASE]:
            raise InstallError("The Codex package reported an unexpected version.")
        assistants._codex_catalog(program)
    except (OSError, subprocess.SubprocessError, ProtocolError) as exc:
        raise InstallError(
            "Codex could not open its model list. Check your Codex configuration and try again."
        ) from exc


def install(progress: Callable[[str], None]) -> str:
    target = codex_host.target()
    if target is None:
        raise InstallError("Automatic Codex setup is available on Linux for Intel, AMD, and ARM64 computers.")
    asset = f"codex-package-{target}.tar.gz"
    bundle = BUNDLES[target]
    folder = codex_host.folder()
    with file_updates(folder):
        if existing := codex_host.managed():
            try:
                _check(existing)
            except InstallError:
                pass
            else:
                return existing
        if shutil.disk_usage(folder).free < bundle.size + EXPANDED_LIMIT + 32 * 1024**2:
            raise InstallError("Free about 1 GB of disk space, then try Codex setup again.")
        with tempfile.TemporaryDirectory(dir=folder, prefix=".install-") as temporary:
            archive = Path(temporary) / asset
            staged = Path(temporary) / "runtime"
            staged.mkdir(mode=0o700)
            progress("Downloading Codex from OpenAI. This can take a few minutes.")
            _download(asset, bundle, archive)
            progress("Checking and unpacking the Codex download.")
            _unpack(archive, staged)
            program = staged / "bin" / "codex"
            progress("Checking that Codex can open its model list.")
            _check(str(program))
            runtime = folder / f"{codex_host.RELEASE}-{uuid.uuid4().hex}"
            staged.rename(runtime)
            try:
                atomic_text(folder / "active", runtime.name)
            except OSError:
                shutil.rmtree(runtime, ignore_errors=True)
                raise
    return str(runtime / "bin" / "codex")


class Setup:
    """One download at a time in this local app. A second process uses the file lock."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = "idle"
        self.message = ""

    def status(self) -> dict[str, str]:
        with self.lock:
            return {"state": self.state, "message": self.message}

    def start(self) -> dict[str, str]:
        with self.lock:
            if self.state != "installing":
                self.state = "installing"
                self.message = "Preparing Codex setup."
                threading.Thread(target=self._run, daemon=True).start()
        return self.status()

    def _progress(self, message: str) -> None:
        with self.lock:
            self.message = message

    def _run(self) -> None:
        try:
            install(self._progress)
        except InstallError as exc:
            state, message = "failed", str(exc)
        except (OSError, tarfile.TarError):
            state, message = "failed", "Could not finish Codex setup. Keep the page open and try again."
        else:
            state, message = "ready", "Codex is installed. Choose a model below."
        with self.lock:
            self.state, self.message = state, message
