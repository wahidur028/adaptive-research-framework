"""Pinned review evidence and exclusive Hybrid journals on local filesystems.

POSIX hosts keep the original descriptor-relative reads and flock targets.
On Windows, keep ancestors open without delete sharing, reject reparse points
on the opened objects and let the OS release exclusive locks on process exit.
The application runs as the trusted owner of a private local study directory.
"""

from __future__ import annotations

import os
import stat
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .models import Hold

if sys.platform == "win32":
    import ctypes
    import msvcrt
    from ctypes import wintypes as wt

    from ..files import windows_name

    _win = ctypes.WinDLL("kernel32", use_last_error=True)
    _create = _win.CreateFileW
    _create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    _create.restype = wt.HANDLE
    _attributes = _win.GetFileInformationByHandleEx
    _attributes.argtypes = [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD]
    _attributes.restype = wt.BOOL
    _close = _win.CloseHandle
    _close.argtypes = [wt.HANDLE]
    _close.restype = wt.BOOL
    _OPEN_REPARSE_POINT = 0x00200000
    _BACKUP_SEMANTICS = 0x02000000
    _LIST_DIRECTORY = 0x01
    _READ_ATTRIBUTES = 0x80
    _GENERIC_READ = 0x80000000
    _GENERIC_WRITE = 0x40000000
    _SHARE_READ, _SHARE_READ_WRITE = 1, 3
    _CREATE_NEW, _OPEN_EXISTING, _OPEN_ALWAYS = 1, 3, 4
    _ATTRIBUTE_TAG_INFO = 9
    _SHARING_VIOLATION = 32

    def _windows_open(
        stack: ExitStack,
        path: Path,
        *,
        directory: bool = False,
        write: bool = False,
        create: bool = False,
        lock: bool = False,
    ) -> int:
        name = path.name
        if "\x00" in name or ":" in name or name.endswith((" ", ".")) or windows_name(name) != name:
            raise OSError("Invalid Windows file name.")
        # No FILE_SHARE_DELETE. Never truncate a sidecar or a database on open.
        # An attributes-only handle does not participate in sharing checks.
        access = (_LIST_DIRECTORY | _READ_ATTRIBUTES) if directory else _GENERIC_READ
        if write or lock:
            access |= _GENERIC_WRITE
        share = 0 if lock else (_SHARE_READ_WRITE if write or directory else _SHARE_READ)
        disposition = _OPEN_ALWAYS if lock else (_CREATE_NEW if create else _OPEN_EXISTING)
        flags = _OPEN_REPARSE_POINT | (_BACKUP_SEMANTICS if directory else 0)
        handle = _create(str(path), access, share, None, disposition, flags, None)
        if handle == wt.HANDLE(-1).value:
            err = ctypes.get_last_error()
            if lock and err == _SHARING_VIOLATION:
                raise BlockingIOError("Another process holds this journal lock.")
            raise ctypes.WinError(err)
        try:
            # FILE_ATTRIBUTE_TAG_INFO contains two DWORD fields, attributes and tag.
            info = (wt.DWORD * 2)()
            if not _attributes(handle, _ATTRIBUTE_TAG_INFO, info, ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            if (
                info[0] & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or bool(info[0] & stat.FILE_ATTRIBUTE_DIRECTORY) != directory
            ):
                raise OSError("Unexpected file type or Windows reparse point.")
            if directory:
                stack.callback(_close, handle)
                return -1
            mode = os.O_BINARY | (os.O_RDWR if write or lock else os.O_RDONLY)
            fd = msvcrt.open_osfhandle(handle, mode)
        except BaseException:
            _close(handle)
            raise
        # open_osfhandle transferred handle ownership to the descriptor.
        stack.callback(os.close, fd)
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise OSError("Expected a regular file with a single link.")
        return fd

    def _pin_windows(stack: ExitStack, parent: Path, *, create: bool = False) -> None:
        if (
            not parent.is_absolute()
            or len(parent.drive) != 2
            or parent.drive[1] != ":"
            or ".." in parent.parts
        ):
            raise OSError("Choose a local Windows study directory.")
        for component in (*reversed(parent.parents), parent):
            # A local drive root cannot be replaced by a junction.
            if component == Path(parent.anchor):
                continue
            if create:
                try:
                    _windows_open(stack, component, directory=True)
                    continue
                except FileNotFoundError:
                    component.mkdir(mode=0o700, exist_ok=True)
            _windows_open(stack, component, directory=True)

    def _windows_lock(stack: ExitStack, path: Path, *, wait: bool) -> None:
        # SQLite uses byte-range locks on its own database. Lock a different
        # object, non-destructively. Never delete the sidecar on release.
        sidecar = path.with_name(path.name + ".lock")
        deadline = time.monotonic() + 5
        while True:
            try:
                _windows_open(stack, sidecar, lock=True)
                return
            except BlockingIOError:
                if not wait or time.monotonic() >= deadline:
                    raise
                time.sleep(0.01)

else:
    import fcntl


@contextmanager
def open_evidence(root: Path, parts: list[str]) -> Iterator[int]:
    """Read a single-link regular file through a pinned directory chain."""
    if not parts or any(
        part in ("", ".", "..") or "/" in part or "\\" in part or "\x00" in part for part in parts
    ):
        raise OSError("Expected relative path components.")
    with ExitStack() as stack:
        if sys.platform == "win32":
            if any(":" in part for part in parts):
                raise OSError("Invalid Windows file name.")
            path = root.joinpath(*parts)
            _pin_windows(stack, path.parent)
            fd = _windows_open(stack, path)
        else:
            flags = os.O_RDONLY | os.O_NOFOLLOW
            directory = os.open(root, flags | os.O_DIRECTORY)
            stack.callback(os.close, directory)
            for part in parts[:-1]:
                directory = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
                stack.callback(os.close, directory)
            fd = os.open(parts[-1], flags | os.O_NONBLOCK, dir_fd=directory)
            stack.callback(os.close, fd)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OSError("Expected a regular file with a single link.")
        yield fd


def _present(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Hold("Invalid resource record path.")
    return True


@contextmanager
def ledger_files(path: Path, marker: Path) -> Iterator[bool]:
    """Serialize first creation and later writes. A partial pair must stay blocked."""
    parent = path.parent
    if parent.resolve() != parent:
        raise Hold("Use the study's protected resource directory.")
    with ExitStack() as stack:
        if sys.platform == "win32":
            _pin_windows(stack, parent, create=True)
            _windows_lock(stack, path, wait=True)
        else:
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX)
        fresh = not _present(path)
        if _present(marker) == fresh:
            raise Hold("Incomplete resource history. Restore the matching record pair.")
        for part in (path, marker):
            if sys.platform == "win32":
                _windows_open(stack, part, write=True, create=fresh)
            elif fresh:
                part.touch(mode=0o600, exist_ok=False)
        yield fresh


@contextmanager
def panel_lock(path: Path) -> Iterator[bool]:
    """Hold a nonblocking lock over a complete panel, outside SQLite transactions."""
    if path.parent.resolve() != path.parent:
        raise Hold("Use a study-local panel journal without links.")
    with ExitStack() as stack:
        if sys.platform == "win32":
            _pin_windows(stack, path.parent, create=True)
            _windows_lock(stack, path, wait=False)
            fd = _windows_open(stack, path, write=True, create=not _present(path))
        else:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
            stack.callback(os.close, fd)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise Hold("Use a regular study-local panel journal.")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.path.samestat(info, path.lstat()):
            raise Hold("Use a regular study-local panel journal.")
        yield info.st_size == 0
