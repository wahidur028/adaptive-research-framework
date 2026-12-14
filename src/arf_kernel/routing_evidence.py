"""Build a blinded review packet from one live ARF submission.

Only registered work and approved assignment inputs supply file contents.
Upload references describe provenance. Native independent PDF page checks
remain mandatory, and this read-only projection never issues page receipts.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
from pathlib import Path
from typing import Any

from . import attachments, checklist, permissions
from .continuity import closing_kernel
from .kernel import Kernel, KernelError
from .routing.secure_io import open_evidence
from .store import StoreError

MAX_BYTES = 131072
_SIZE_HOLD = "Review evidence exceeds 128 KiB. Split the work into smaller complete submissions."
_TEXT_HOLD = "Panel review needs complete, nonempty UTF-8 text. Submit a text work product for review."
_CHANGED = "Evidence changed during review preparation. Refresh the task and recheck the submission."
_CREDENTIAL = re.compile(
    r"(?i)(?:\bbearer\s+\S+|\b(?:authorization|password|api[-_ ]?key|access[-_ ]?token|"
    r"secret[-_ ]?key)[\"']?\s*[:=]\s*\S+|\b(?:sk-|ghp_|github_pat_)[\w-]{12,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)


def _safe(text: str) -> str:
    if _CREDENTIAL.search(text):
        raise KernelError("Review material may contain credentials. Remove sensitive material and resubmit.")
    return text


def _submitted(k: Kernel, key: str) -> dict[str, Any]:
    k._agent_may_act(k.state())
    item = checklist._row(checklist.board(k, fresh=True), key)
    if item["status"] != "submitted" or not item.get("proof", {}).get("files"):
        raise KernelError("Review requires a current submitted task with intact outputs and inputs.")
    return item


def _file(k: Kernel, name: str, expected: str, remaining: int) -> bytes:
    parts = attachments.components(_safe(name))
    path = checklist._path(k, name)
    if permissions.file_issue(k.root, path, checklist.VERIFIER, writing=False):
        raise KernelError("Review cannot access protected files.")
    if path.suffix and path.suffix[1:].casefold() not in attachments.TEXT:
        raise KernelError(_TEXT_HOLD)
    with open_evidence(k.root, parts) as fd:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise KernelError(_CHANGED)
        if info.st_size > remaining:
            raise KernelError(_SIZE_HOLD)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(remaining + 1)
        if len(data) != info.st_size or hashlib.sha256(data).hexdigest() != expected:
            raise KernelError(_CHANGED)
        return data


def _build(k: Kernel, key: str) -> str:
    row = _submitted(k, key)
    proof = row["proof"]
    result: dict[str, Any] = {
        "format": "arf-panel-v1",
        "task": key,
        "objective": _safe(row["title"]),
        "checks": [_safe(check) for check in row.get("checks", [])],
        "source": None,
    }
    if row.get("source"):
        name = _safe(row["source"])
        attachments.components(name)
        checklist._path(k, name, source=True)
        if not row.get("source_hash"):
            raise KernelError("Missing upload provenance. Restart the source review.")
        result["source"] = {"path": name, "sha256": row["source_hash"]}
    remaining = MAX_BYTES
    for section, files in (("outputs", proof["files"]), ("inputs", proof.get("inputs", {}))):
        items = []
        for name, sha in sorted(files.items()):
            raw = _file(k, name, sha, remaining)
            remaining -= len(raw)
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise KernelError(_TEXT_HOLD) from None
            if not text.removeprefix("\ufeff").strip() or re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f]", text):
                raise KernelError(_TEXT_HOLD)
            items.append({"path": name, "sha256": sha, "text": _safe(text)})
        result[section] = items
    encoded = json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_BYTES:
        raise KernelError(_SIZE_HOLD)
    if _submitted(k, key)["stamp"] != row["stamp"]:
        raise KernelError(_CHANGED)
    return encoded


def packet(root: Path, key: str) -> str:
    """Return deterministic UTF-8 JSON for exactly one submitted T/W revision."""
    try:
        if root.absolute() != root.resolve(strict=True) or Kernel.find_root(root) != root.absolute():
            raise KernelError("Select the original study folder.")
        with closing_kernel(str(root.absolute())) as k:
            return _build(k, key)
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        StoreError,
        sqlite3.Error,
    ):
        raise KernelError(
            "Cannot safely read this submission. Refresh the study and recheck evidence."
        ) from None
