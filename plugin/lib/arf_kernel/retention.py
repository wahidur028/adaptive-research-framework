"""Study-scoped researcher operations. Only user-confirmed purge removes a nonempty study."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import stat
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import checklist, continuity, home, memory, notices, tasks, tracing
from .files import file_updates
from .kernel import Kernel, KernelError, State
from .sessions import Chats
from .store import StoreError

ACTIONS = ("trash", "restore", "purge", "clear", "forget")


def can_purge() -> bool:
    """Only offer permanent deletion when the runtime can remove directories safely."""
    return shutil.rmtree.avoids_symlink_attacks


def _linked(info: os.stat_result) -> bool:
    # Directory junctions are not symlinks. Never descend into a reparse point on Windows.
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def is_link(path: Path) -> bool:
    try:
        return _linked(path.lstat())
    except FileNotFoundError:
        return False


def identity(path: Path) -> str:
    info = path.lstat()
    return f"{info.st_dev}:{info.st_ino}"


def managed(k: Kernel, s: State) -> bool:
    """Only browser-created, dedicated study folders are eligible for recursive deletion."""
    root = k.root
    if (
        not s.linked_required
        or not root.is_absolute()
        or root == Path.home().resolve()
        or is_link(root)
        or os.path.ismount(root)
        or root.parent == root
        or root in home.home().resolve().parents
        or root == home.home().resolve()
        or home.home().resolve() in root.parents
    ):
        return False
    info = continuity.route(k)
    if "managed" in info:
        return bool(info["managed"] == {"path": str(root), "directory": identity(root)})
    # 0.12.0 wrote a browser pin and used the selected studies folder and a generated slug.
    slug = re.sub(r"[^a-z0-9]+", "-", s.project.lower()).strip("-")[:40].strip("-") or "study"
    return (
        "pin" in info
        and root.parent == home.studies().resolve()
        and re.fullmatch(re.escape(slug) + r"(?:-[0-9]+)?", root.name) is not None
    )


def _check(path: Path, base: Path) -> None:
    current = base
    for part in path.relative_to(base).parts:
        current /= part
        if is_link(current):
            raise KernelError("A file or directory is linked. No automatic deletion is permitted here.")
    if path.resolve() != base.resolve() / path.relative_to(base) or (
        path.is_file() and path.stat().st_nlink != 1
    ):
        raise KernelError("A file or directory is linked. No automatic deletion is permitted here.")


def inventory(path: Path, *, study: bool = False) -> tuple[str, int, int]:
    """Bind preview to directory and file identities and revisions, never descend through links."""
    digest = hashlib.sha256()
    count = size = 0
    if not path.exists():
        return "", 0, 0
    device = path.stat().st_dev
    stack = [path]
    while stack:
        item = stack.pop()
        relative = item.relative_to(path).as_posix()
        info = item.lstat()
        if info.st_dev != device or _linked(info):
            raise KernelError("Linked or mounted content requires manual review. Keep the folder.")
        if study and item.name.casefold() in (".git", ".svn", ".hg"):
            raise KernelError("This folder contains a repository. Keep the folder.")
        if stat.S_ISDIR(info.st_mode):
            if item != path and (
                os.path.ismount(item)
                or (
                    study
                    and (
                        (item.name.casefold() == ".arf" and relative != ".arf")
                        or (item / home.RECORD).exists()
                    )
                )
            ):
                raise KernelError(
                    "This folder contains a mount, repository or nested study. Keep the folder."
                )
            row: tuple[Any, ...] = (relative, info.st_dev, info.st_ino)
            stack.extend(sorted(item.iterdir(), reverse=True))
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            if study and relative == ".arf/continuity/supervisor.lock":
                continue
            count += 1
            size += info.st_size
            row = (relative, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        else:
            raise KernelError("A file is shared or has an unsupported type. Keep the folder.")
        digest.update(json.dumps(row).encode())
    return digest.hexdigest(), count, size


def _require_listed(path: str, action: str) -> None:
    if action not in ACTIONS or not isinstance(path, str):
        raise KernelError("Choose a study and an action.")
    present = (
        path in home.trash()
        if action in ("restore", "purge", "forget")
        else path in {str(p) for p in home.known()}
    )
    if not present:
        raise KernelError("The study list changed. Open the list again.")
    root = Path(path)
    if not root.is_absolute() or root.resolve() != root or is_link(root) or root == root.parent:
        raise KernelError("This study requires a real local directory.")
    _check(root / home.RECORD, root)
    if not (root / home.RECORD).is_file():
        raise KernelError("The original study record is missing.")


def _locations(k: Kernel, chats: Chats) -> tuple[Path, Path]:
    chat = chats._file(str(k.root))
    trace = chats.traces.directory(tracing.study_key(k))
    for local in (chat, trace, chats.traces.root / "mlflow.db", chats.traces.root / "export-lock"):
        _check(local, home.home())
    if (chat.exists() and not chat.is_file()) or (trace.exists() and not trace.is_dir()):
        raise KernelError("Unexpected study history storage. Check the app data folder.")
    return chat, trace


def _manifest(k: Kernel, chats: Chats, action: str) -> dict[str, Any]:
    s = k.state()
    root = k.root
    path = str(root)
    entry = home.trash().get(path)
    stamp = {
        "name": s.project,
        "directory": identity(root),
        "record": identity(root / home.RECORD),
        "study": k.store.genesis,
    }
    if entry and any(entry.get(key) != value for key, value in stamp.items()):
        raise KernelError("The original study or record was replaced. Review the folder before continuing.")
    if chats.read(path, 0)["busy"]:
        raise KernelError("Stop the active assistant before changing history.")
    if action in ("trash", "purge", "forget"):
        if any(job["state"] in ("reserved", "dispatched") for job in s.jobs.values()):
            raise KernelError("Resolve open reservations or dispatched runs before removing the study.")
        if any(t["status"] == "running" for t in tasks.listing(k, s)):
            raise KernelError("Finish or block running team tasks before removing the study.")
    if action == "purge" and not managed(k, s):
        raise KernelError(
            "Only a dedicated browser study folder can be deleted here. Use Forget to keep the files."
        )
    if action == "purge" and not can_purge():
        raise KernelError("Permanent deletion is unavailable on this system. Use Forget to keep the files.")
    chat, trace = _locations(k, chats)
    trace_rows = inventory(trace) if action in ("clear", "purge", "forget") else ("", 0, 0)
    study_rows = inventory(root, study=True) if action == "purge" else ("", 0, 0)
    route = continuity.route(k)
    register = checklist.board(k, s)
    token = [
        action,
        path,
        stamp,
        k.store.head().hash,
        route,
        entry,
        inventory(chat),
        trace_rows,
        study_rows,
        register["stamp"],
    ]
    return {
        "action": action,
        "path": path,
        "name": s.project,
        "stamp": stamp,
        "digest": hashlib.sha256(json.dumps(token, sort_keys=True).encode()).hexdigest(),
        "messages": chats.read(path, 0)["total"],
        "turns": len(list(trace.glob("*.jsonl"))),
        "contents": study_rows[0],
        "files": study_rows[1],
        "bytes": study_rows[2],
        "managed": managed(k, s),
        "typed": action in ("purge", "forget"),
        "events": k.store.head().seq,
        "requirements": register["summary"]["total"],
    }


def _clear_traces(k: Kernel, chats: Chats, trace: Path) -> None:
    traces = chats.traces
    if (
        (traces.root / "mlflow.db").exists()
        or (trace / "mlflow-artifacts").exists()
        or any(trace.glob("*.mlflow"))
    ):
        if not traces.ready or not (traces.root / "mlflow.db").is_file():
            raise KernelError(
                "The local MLflow store is unavailable. Restore tracing before clearing exported history."
            )
        try:
            subprocess.run(
                [
                    str(traces.python),
                    "-m",
                    "arf_kernel.trace_export",
                    str(traces.root),
                    "--clear",
                    tracing.study_key(k),
                ],
                cwd=traces.root,
                env=traces._local_env(),
                capture_output=True,
                timeout=90,
                check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise KernelError("Local trace removal could not be verified. Check MLflow and retry.") from exc
    if trace.exists():
        shutil.rmtree(trace)


def _clear(k: Kernel, chats: Chats, *, keep: bool) -> None:
    path = str(k.root)
    _, trace = _locations(k, chats)
    _clear_traces(k, chats, trace)
    if keep:
        old = continuity.route(k)
        state: dict[str, Any] = {
            key: old[key] for key in ("pin", "managed", "routing_revision") if key in old
        }
        state.update(status="ready", restart=True, epoch=continuity.selection_revision(old) + 1)
        continuity.save(k, state)
        continuity.snapshot(k)
    chats.forget(path)
    notices.forget(f"{k.root.resolve()}\n{k.store.genesis}")


@contextmanager
def _locked(path: str, action: str, chats: Chats) -> Iterator[Kernel]:
    _require_listed(path, action)
    lease = continuity.claim(path)
    try:
        _require_listed(path, action)
        with continuity.closing_kernel(path) as k:
            _locations(k, chats)
            with file_updates(chats.traces.root / "export-lock"), k.store.transaction():
                yield k
    finally:
        lease.release()


def apply(
    path: str, action: str, chats: Chats, *, expected: str | None = None, typed: str = ""
) -> dict[str, Any]:
    staged = None
    try:
        with _locked(path, action, chats) as k:
            plan = _manifest(k, chats, action)
            if expected is None:
                return plan
            if plan["digest"] != expected:
                raise KernelError("The study or its history changed. Review a new preview.")
            if plan["typed"] and typed != plan["name"]:
                raise KernelError("The study name did not match. Review again.")
            root = k.root
            if action == "trash":
                home.move_to_trash(
                    root, {**plan["stamp"], "at": memory.now(), "managed": "yes" if plan["managed"] else "no"}
                )
                return {"done": "Study moved to Trash. Restore it from My studies."}
            if action == "restore":
                home.leave_trash(root, restore=True)
                return {"done": "Study restored with its history and files."}
            if action == "clear":
                _clear(k, chats, keep=True)
                return {"done": "Local chat and detailed traces cleared. The study and its memory remain."}
            if action == "forget":
                _clear(k, chats, keep=True)
                home.leave_trash(root, restore=False)
                return {"done": "Local chat cleared and study unlisted. The study folder stays on disk."}
            # Atomically detach this exact study before recursive removal. No user-supplied destination.
            if action != "purge" or not can_purge():
                raise KernelError("This system cannot safely delete a folder. Keep the files.")
            _clear(k, chats, keep=False)
            if _manifest_for_delete(k, plan) != plan["stamp"]["directory"]:
                raise KernelError("The study folder changed. Its files were kept.")
            staged = root.with_name(".arf-deleting-" + secrets.token_hex(16))
            root.rename(staged)
            if identity(staged) != plan["stamp"]["directory"]:
                raise KernelError("The study folder changed. Manual recovery is required.")
        assert staged is not None
        shutil.rmtree(staged)
        home.leave_trash(root, restore=False)
        return {"done": "Study folder, local chat and detailed traces permanently deleted."}
    except (OSError, StoreError, RuntimeError, sqlite3.Error) as exc:
        if staged is not None and staged.exists():
            raise KernelError(f"Deletion incomplete. Recover remaining files from {staged}.") from exc
        raise KernelError("History operation incomplete. Check local storage and refresh the study.") from exc


def _manifest_for_delete(k: Kernel, plan: dict[str, Any]) -> str:
    _require_listed(str(k.root), "purge")
    if inventory(k.root, study=True)[0] != plan["contents"]:
        raise KernelError("Files changed while removing history. The study folder was kept.")
    if identity(k.root / home.RECORD) != plan["stamp"]["record"] or not managed(k, k.state()):
        raise KernelError("The record changed. The study folder was kept.")
    return identity(k.root)


def only_generated(record: Path) -> bool:
    """Retain any unfamiliar record contents, including user backups and linked files."""
    try:
        names = {home.RECORD.name, "continuity"}
        allowed = {"assistant.json", "handoff.md", "supervisor.lock"}
        directory = record / "continuity"
        if (
            is_link(record)
            or not (record / home.RECORD.name).is_file()
            or (record / home.RECORD.name).stat().st_nlink != 1
        ):
            return False
        if any(p.name not in names or is_link(p) for p in record.iterdir()):
            return False
        return not directory.exists() or all(
            p.name in allowed and not is_link(p) and p.is_file() and p.stat().st_nlink == 1
            for p in directory.iterdir()
        )
    except OSError:
        return False
