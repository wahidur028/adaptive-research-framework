"""Host-specific operations for approved job launch and observation."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path, PureWindowsPath
from typing import Any


def native_exe(program: str | None) -> str | None:
    """Windows provider processes must be direct, absolute executables, never shell wrappers."""
    if not program:
        return None
    path = Path(program)
    if not path.is_absolute() or path.suffix.lower() != ".exe":
        return None
    try:
        target = path.resolve(strict=True)
        if target.suffix.lower() == ".exe" and target.is_file():
            return str(target)
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def windows_provider(
    name: str, which: Callable[[str], str | None] = shutil.which, extra: Iterable[Path] = ()
) -> str | None:
    """Never let Windows' implicit current-directory search select a study file as a CLI."""
    filename = name + ".exe"
    if which is not shutil.which:
        return native_exe(which(filename))
    for item in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(item.strip('"'))
        if not directory.is_absolute() or directory == Path.cwd():
            continue
        if found := native_exe(str(directory / filename)):
            return found
    for candidate in (Path.home() / ".local" / "bin" / filename, *extra):
        if found := native_exe(str(candidate)):
            return found
    return None


def detached_options(*, windows: bool | None = None) -> dict[str, Any]:
    """Keep a supervisor alive after the command that starts it returns."""
    native_windows = (os.name == "nt") if windows is None else windows
    if native_windows:
        group = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        detached = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        return {"creationflags": group | detached}
    return {"start_new_session": True}


def process_alive(pid: int) -> bool | None:
    """Probe a known PID without signaling it. None means the state could not be read."""
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return None
    return True


def _windows_alive(pid: int) -> bool | None:
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return False if ctypes.get_last_error() == 87 else None  # ERROR_INVALID_PARAMETER
    try:
        result = kernel.WaitForSingleObject(handle, 0)
        if result == 0x00000102:  # WAIT_TIMEOUT
            return True
        if result == 0:  # WAIT_OBJECT_0
            return False
        return None
    finally:
        kernel.CloseHandle(handle)


def job_command(entry: dict[str, Any]) -> tuple[str | list[str], bool]:
    """Use literal args for a portable run, or the original shell command on POSIX."""
    argv = entry.get("argv")
    if argv is None:
        if os.name == "nt":
            raise ValueError(
                "reserve the job again with --argv on Windows so you can approve its exact arguments"
            )
        return str(entry["command"]), True
    command = [str(arg) for arg in argv]
    if os.name == "nt":
        program = shutil.which(command[0]) or command[0]
        if PureWindowsPath(program).suffix.lower() in (".bat", ".cmd"):
            raise ValueError("choose a native executable for this Windows job")
        command[0] = program
    return command, False
