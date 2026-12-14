"""Reference reports are supplemental files. The study record never depends on them."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
from collections import Counter
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import home, reference_input
from .files import atomic_text
from .kernel import Kernel, KernelError, file_sha256
from .publication import MARKDOWN_TYPES, TEXT_LIMIT, _within
from .reference_input import Snapshot
from .reference_lookup import Lookup

SCHEMA = "arf-reference-audit-1"
REPORT = re.compile(r"reference-audit-[0-9]{8}T[0-9]{12}Z-[0-9a-f]{8}\.json")
OUTPUT_LIMIT = 16 * 1024 * 1024


def _instant() -> str:
    return datetime.now(UTC).isoformat()


def _preference(root: Path) -> str:
    return "reference_fasttrack_" + hashlib.sha256(str(root).encode("utf-8")).hexdigest()


def fasttrack_enabled(root: Path) -> bool:
    return home.choice(_preference(root)) is True


def prepare(
    kernel: Kernel, source: Path | None = None, bibliography: Path | None = None
) -> tuple[Snapshot, int | None]:
    if source is not None:
        return reference_input.take(kernel.root, source, bibliography=bibliography), None
    manuscript = kernel.state().artifacts.get("manuscript")
    if not manuscript or Path(manuscript["path"]).suffix.casefold() not in MARKDOWN_TYPES:
        raise KernelError("Ask the Writing Team to save a Markdown manuscript before checking references.")
    return (
        reference_input.take(
            kernel.root, kernel.root / manuscript["path"], manuscript["sha256"], bibliography
        ),
        int(manuscript["version"]),
    )


def _folder(root: Path) -> Path:
    folder = root / "outputs"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise KernelError("The reference check needs an outputs folder inside this study.")
    return folder


def _save(path: Path, report: dict[str, Any]) -> None:
    try:
        _folder(path.parent.parent)
        data = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if len(data.encode("utf-8")) > OUTPUT_LIMIT:
            raise KernelError("This reference check exceeded its report size limit.")
        atomic_text(path, data)
        if not path.is_file():
            raise KernelError("The reference check could not confirm the saved report.")
    except OSError as exc:
        raise KernelError(
            "The reference check could not save its report in the study's outputs folder."
        ) from exc


def begin(
    root: Path,
    snapshot: Snapshot,
    version: int | None,
    use_fasttrack: bool,
    local_only: bool = False,
) -> tuple[Path, dict[str, Any]]:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = _folder(root) / f"reference-audit-{stamp}-{secrets.token_hex(4)}.json"
    keys = Counter(entry.key for entry in snapshot.entries if entry.key)
    rows = []
    for entry in snapshot.entries:
        locations = snapshot.citations.get(entry.key, [])
        links = "manual-mapping"
        if entry.key and keys[entry.key] > 1:
            links = "duplicate-key"
        elif locations:
            links = "linked"
        elif entry.key and snapshot.checks_links:
            links = "no-citation-marker"
        rows.append(
            {
                "key": entry.key,
                "line": entry.line,
                "draft": entry.text[:900],
                "fields": entry.fields,
                "citation_lines": locations,
                "citation_links": links,
                "bibliography": "unchecked",
                "eligibility": "needs-official-check",
                "claim_support": "needs-source-review" if locations else "no-linked-citation",
            }
        )
    unlisted = [{"key": key, "lines": lines} for key, lines in snapshot.citations.items() if key not in keys]
    notes = snapshot.notes[:1000]
    if len(unlisted) > 1000:
        notes.append(f"The check recorded {len(unlisted)} unlisted markers. It displays the first 1,000.")
    if len(snapshot.notes) > 1000:
        notes.append(f"The check recorded {len(snapshot.notes)} parsing notes. It displays the first 1,000.")
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "path": path.relative_to(root).as_posix(),
        "state": "checking",
        "started_at": _instant(),
        "inputs": snapshot.inputs,
        "manuscript_version": version,
        "lookup_mode": "local-only" if local_only else "fasttrack" if use_fasttrack else "direct",
        "rows": rows,
        "manuscript_excerpts": snapshot.excerpts,
        "unlisted_markers": unlisted[:1000],
        "unlisted_marker_count": len(unlisted),
        "notes": notes,
        "limits": [
            "Bibliographic agreement covers the fields listed as checked.",
            "A registry miss or incomplete metadata requires a source check.",
            "Claim support and eligibility require the team's review of the exact source.",
            "Retraction and update flags depend on the available records and require independent confirmation.",
        ],
    }
    _save(path, report)
    return path, report


def complete(path: Path, report: dict[str, Any], snapshot: Snapshot) -> None:
    lookups = Lookup(report["lookup_mode"] == "fasttrack")
    try:
        if report["lookup_mode"] != "local-only":
            last_saved = time.monotonic()
            for entry, row in zip(snapshot.entries, report["rows"], strict=True):
                row.update(lookups.check(entry, bool(row["citation_lines"])))
                if lookups.fasttrack is not None:
                    report["fasttrack_version"] = lookups.fasttrack.version
                report["unavailable_routes"] = sorted(lookups.unavailable)
                if time.monotonic() - last_saved >= 1:
                    _save(path, report)
                    last_saved = time.monotonic()
        report.update(state="finished", finished_at=_instant())
        _save(path, report)
    finally:
        if lookups.fasttrack is not None:
            with suppress(OSError, ValueError):
                lookups.fasttrack.close()


def latest(root: Path) -> dict[str, Any] | None:
    folder = _folder(root)
    for path in sorted(folder.glob("reference-audit-*.json"), reverse=True):
        if path.is_symlink() or not REPORT.fullmatch(path.name):
            continue
        try:
            if path.stat().st_size > OUTPUT_LIMIT:
                continue
            found = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(found, dict) and found.get("schema") == SCHEMA and isinstance(found.get("rows"), list):
            found["path"] = path.relative_to(root).as_posix()
            return found
    return None


def current(kernel: Kernel, report: dict[str, Any], *, registered: bool = False) -> bool:
    """Check the file bytes again before presenting a report as current."""
    try:
        inputs = report["inputs"]
        manuscript = inputs["manuscript"]
        if registered:
            entry = kernel.state().artifacts.get("manuscript")
            if (
                not entry
                or entry["sha256"] != manuscript["sha256"]
                or entry["version"] != report["manuscript_version"]
            ):
                return False
            if (
                _within(kernel.root, kernel.root / entry["path"]).relative_to(kernel.root).as_posix()
                != manuscript["path"]
            ):
                return False
        for item in inputs.values():
            path = _within(kernel.root, kernel.root / item["path"])
            if path.stat().st_size > TEXT_LIMIT or file_sha256(path) != item["sha256"]:
                return False
        return True
    except (KernelError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def summary(kernel: Kernel, report: dict[str, Any]) -> dict[str, Any]:
    return {
        "path": report["path"],
        "state": report.get("state"),
        "current": current(kernel, report, registered=report.get("manuscript_version") is not None),
        "lookup_mode": report.get("lookup_mode"),
        "bibliography": dict(Counter(row.get("bibliography") for row in report["rows"])),
        "unlisted_markers": report.get("unlisted_marker_count"),
        "notes": report.get("notes", []),
    }


class Checks:
    """Run explicit browser checks in the background and expose their saved progress."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: set[Path] = set()
        self._errors: dict[Path, str] = {}

    def running(self, root: Path) -> bool:
        with self._lock:
            return root in self._running

    def configure(self, root: Path, enabled: bool) -> None:
        with self._lock:
            if root in self._running:
                raise KernelError("Change this option after the current reference check finishes.")
            home.set_setting(_preference(root), enabled)

    def start(self, kernel: Kernel, local_only: bool) -> None:
        root = kernel.root
        with self._lock:
            if root in self._running:
                return
            if len(self._running) >= 2:
                raise KernelError("Two studies are checking references. Try again when one finishes.")
            snapshot, version = prepare(kernel)
            report, progress = begin(root, snapshot, version, fasttrack_enabled(root), local_only)
            self._errors.pop(root, None)
            self._running.add(root)
            worker = threading.Thread(target=self._work, args=(root, report, progress, snapshot), daemon=True)
            try:
                worker.start()
            except RuntimeError as exc:
                self._running.discard(root)
                raise KernelError("The background reference check could not start. Try again.") from exc

    def _work(self, root: Path, path: Path, report: dict[str, Any], snapshot: Snapshot) -> None:
        error = ""
        try:
            complete(path, report, snapshot)
        except KernelError as exc:
            error = str(exc)
        except Exception:
            error = "The reference check stopped. Open the saved progress or try again."
        finally:
            with self._lock:
                if error:
                    self._errors[root] = error
                self._running.discard(root)

    def status(self, kernel: Kernel) -> dict[str, Any]:
        with self._lock:
            running = kernel.root in self._running
            error = self._errors.get(kernel.root, "")
        report = latest(kernel.root)
        if report and report.get("state") == "checking" and not running and not error:
            error = "The check was interrupted. Open the saved progress or check again."
        return {
            "fasttrack": fasttrack_enabled(kernel.root),
            "running": running,
            "error": error,
            "report": report,
            "current": report is not None and current(kernel, report, registered=True),
        }
