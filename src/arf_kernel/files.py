"""Portable writes and locking for operational files outside the study record."""

from __future__ import annotations

import ntpath
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path, PureWindowsPath
from tempfile import NamedTemporaryFile


@contextmanager
def file_updates(folder: Path) -> Iterator[None]:
    """Serialize read/modify/write of local app files across processes using SQLite locks."""
    folder.mkdir(parents=True, exist_ok=True)
    try:
        db = sqlite3.connect(folder / "file-lock.db", isolation_level=None, timeout=10)
    except sqlite3.Error as exc:
        raise OSError("the local application files could not be locked") from exc
    with closing(db):
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            raise OSError("the local application files are busy") from exc
        try:
            yield
        finally:
            db.rollback()


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", dir=path.parent, prefix=".arf-tmp-", encoding="utf-8", newline="\n", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def windows_name(name: str) -> str:
    """Make a new name safe for Win32 without changing stored study paths."""
    # Python 3.11 and 3.12 recognise device names, but do not check every invalid character.
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", name).rstrip(" .") or "file"
    is_reserved = getattr(ntpath, "isreserved", None)
    reserved = is_reserved(name) if is_reserved else PureWindowsPath(name).is_reserved()
    return f"arf-{name}" if reserved else name
