"""Bounded, cancellable stdio for trusted, noninteractive provider CLIs.

POSIX selects nonblocking pipes. Windows selectors can only wait for sockets,
so a single helper thread performs the current pipe operation, with no read
ahead. Application callbacks and cancellation always run on the caller thread.
"""

from __future__ import annotations

import os
import selectors
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager, suppress
from functools import partial
from pathlib import Path, PureWindowsPath
from typing import TypeVar

from .models import Hold

_THREADED_IO = os.name == "nt"
_T = TypeVar("_T")
Interval = Callable[[], float]


def executable(program: str, name: str) -> str:
    """Windows shell shims must never interpret worker arguments."""
    if os.name == "nt" and program == name:
        program += ".exe"
    path = shutil.which(program)
    if (
        not path
        or not os.path.isabs(path)
        or (
            os.name == "nt"
            and (
                Path(path).suffix.lower() != ".exe"
                or (not os.path.isabs(program) and Path(path).parent.resolve() == Path.cwd().resolve())
            )
        )
    ):
        raise Hold(f"Select an installed native {name} executable. Windows requires a direct .exe.")
    return path


def workspace(tmp: str) -> Path:
    path = Path(tmp).absolute()
    if sys.platform == "win32":
        from ..windows_access import require_private

        # Windows versions before Python 3.13 ignore a requested 0700.
        # Check the effective ACL before creating any file with study data.
        try:
            require_private(path)
        except Hold:
            raise Hold(
                "Hybrid needs a private local Windows temporary folder. "
                "Check TMPDIR, TEMP and TMP in your Windows profile, then restart ARF."
            ) from None
    return path.resolve()


def same_directory(reported: object, expected: str) -> bool:
    if reported == expected:
        return True
    if os.name != "nt" or not isinstance(reported, str):
        return False
    # Restrict the spelling before touching any file. Never follow a provider-
    # supplied UNC path, symlink or directory traversal to compare identities.
    path = reported.removeprefix("\\\\?\\")
    if not PureWindowsPath(path).is_absolute() or PureWindowsPath(path) != PureWindowsPath(expected):
        return False
    try:
        return os.path.samefile(path, expected)
    except (ValueError, OSError):
        return False


def _windows_env(env: dict[str, str], cwd: str) -> dict[str, str]:
    """Add only OS and account discovery paths to an already filtered environment."""
    result = dict(env)
    for key in (
        "SystemRoot",
        "WINDIR",
        "ProgramFiles",
        "ProgramFiles(x86)",
        "ProgramW6432",
        "ProgramData",
        "LOCALAPPDATA",
        "APPDATA",
        "USERPROFILE",
        "USERNAME",
        "HOMEDRIVE",
        "HOMEPATH",
        "PROCESSOR_ARCHITECTURE",
    ):
        if key in os.environ:
            result[key] = os.environ[key]
    system = Path(result["SystemRoot"])
    result.update(
        PATH=os.pathsep.join((str(system / "System32"), str(system))),
        TMP=cwd,
        TEMP=cwd,
        TMPDIR=cwd,
        HOME=str(Path.home()),
    )
    bash = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")
    if "CLAUDE_CODE_PLUGIN_CACHE_DIR" in result and bash:
        location = Path(bash)
        if location.is_absolute() and location.name.casefold() == "bash.exe" and location.is_file():
            result["CLAUDE_CODE_GIT_BASH_PATH"] = str(location)
    return result


class Worker:
    def __init__(self, proc: subprocess.Popen[bytes]) -> None:
        self.proc = proc
        self.writing = False
        self.pool = (
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="arf-worker") if _THREADED_IO else None
        )

    def _io(self, fd: int, mode: int, operation: Callable[[], _T], interval: Interval) -> _T:
        if self.pool is not None:
            delay = interval()
            self.writing = mode == selectors.EVENT_WRITE
            pending = self.pool.submit(operation)
            while not wait((pending,), timeout=delay).done:
                delay = interval()
            self.writing = False
            return pending.result()
        os.set_blocking(fd, False)
        with selectors.DefaultSelector() as ready:
            ready.register(fd, mode)
            while True:
                if ready.select(interval()):
                    try:
                        return operation()
                    except BlockingIOError:
                        continue

    def read(self, interval: Interval) -> bytes:
        assert self.proc.stdout is not None
        fd = self.proc.stdout.fileno()
        return self._io(fd, selectors.EVENT_READ, lambda: os.read(fd, 65536), interval)

    def write(self, packet: memoryview, interval: Interval) -> None:
        assert self.proc.stdin is not None
        fd = self.proc.stdin.fileno()
        while packet:
            size = self._io(fd, selectors.EVENT_WRITE, partial(os.write, fd, packet), interval)
            if size <= 0:
                raise BrokenPipeError
            packet = packet[size:]

    def completed(self, interval: Interval) -> int:
        while True:
            try:
                return self.proc.wait(timeout=interval())
            except subprocess.TimeoutExpired:
                continue

    def close(self) -> None:
        # On Windows kill the Job owner before joining any thread blocked on
        # the pipes. Closing the last job handle also stops child processes.
        proc = self.proc
        try:
            if proc.stdin and not self.writing:
                with suppress(OSError):
                    proc.stdin.close()
            try:
                proc.wait(timeout=0.5 if proc.stdin and not self.writing else 0)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    if sys.platform == "win32":
                        proc.kill()
                    else:
                        os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        finally:
            if self.pool is not None:
                self.pool.shutdown(wait=True, cancel_futures=True)


@contextmanager
def launch(
    args: list[str], directory: Path, env: dict[str, str], *, source: int | None = None
) -> Iterator[Worker]:
    if os.name == "nt":
        if Path(args[0]).suffix.lower() != ".exe" or not Path(args[0]).is_absolute():
            raise Hold("Windows Hybrid requires a native executable.")
        # The isolated helper must enter its kill-on-close job before starting
        # the provider. A failed job assignment cannot run the provider.
        # Avoid Windows venv redirectors. Terminating an intermediate
        # launcher would leave the real Job owner and its pipes alive.
        python = getattr(sys, "_base_executable", sys.executable)
        if not python or not Path(python).is_absolute() or not Path(python).is_file():
            raise Hold("Windows Hybrid requires an installed Python interpreter.")
        args = [python, "-I", "-S", "-B", str(Path(__file__).with_name("windows_job.py")), *args]
        env = _windows_env(env, str(directory))
    with subprocess.Popen(
        args,
        cwd=directory,
        env=env,
        stdin=subprocess.PIPE if source is None else source,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=os.name == "posix",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        bufsize=0,
    ) as proc:
        worker = Worker(proc)
        try:
            yield worker
        finally:
            worker.close()
