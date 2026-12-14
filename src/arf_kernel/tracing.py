"""Opt-in, per-study conversation capture and local MLflow export."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Protocol
from uuid import uuid4

from . import home
from .files import atomic_text, file_updates
from .kernel import Kernel, KernelError
from .store import StoreError

MLFLOW_VERSION = "3.18.0"
TURN_LIMIT = 8 * 1024 * 1024
BLOCK_TYPES = {"text", "tool_use", "tool_result"}


def study_key(kernel: Kernel) -> str:
    return hashlib.sha256(f"{kernel.root}\n{kernel.store.genesis}".encode()).hexdigest()


class _TextWriter(Protocol):
    def write(self, text: str, /) -> int: ...


class Turn:
    """A bounded, private copy of the events Claude Code sends to ARF."""

    def __init__(self, stream: _TextWriter) -> None:
        self.stream = stream
        self.size = 0
        self.truncated = False
        self.failed = False

    def write(self, event: dict[str, Any], *, final: bool = False) -> None:
        if self.failed or (self.truncated and not final):
            return
        line = json.dumps({"at": time.time_ns(), **event}, ensure_ascii=False) + "\n"
        size = len(line.encode("utf-8", errors="replace"))
        if self.size + size > TURN_LIMIT and not final:
            self.truncated = True
            self.write({"type": "notice", "text": "The detailed trace reached its size limit."}, final=True)
            return
        try:
            self.stream.write(line)
            self.size += size
        except OSError:
            self.failed = True

    def receive(self, event: Any) -> None:
        if not isinstance(event, dict):
            return
        kind = event.get("type")
        if kind in ("assistant", "user"):
            message = event.get("message")
            message = message if isinstance(message, dict) else {}
            blocks = message.get("content")
            if isinstance(blocks, str):
                blocks = [{"type": "text", "text": blocks}]
            if isinstance(blocks, list):
                content = [
                    block for block in blocks if isinstance(block, dict) and block.get("type") in BLOCK_TYPES
                ]
                if content:
                    self.write(
                        {
                            "type": kind,
                            "parent": event.get("parent_tool_use_id"),
                            "content": content,
                            "model": message.get("model"),
                            "usage": message.get("usage"),
                        }
                    )
        elif kind == "result":
            names = (
                "result",
                "duration_ms",
                "total_cost_usd",
                "usage",
                "modelUsage",
                "permission_denials",
                "is_error",
            )
            self.write({"type": "result", **{name: event[name] for name in names if name in event}})
        elif kind == "system" and event.get("subtype") == "init":
            self.write({"type": "session", "session": event.get("session_id"), "model": event.get("model")})


class Traces:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._installing = False
        self._exporting = False
        self._queued = False

    @property
    def root(self) -> Path:
        return home.home() / "tracing"

    @property
    def environment(self) -> Path:
        return self.root / f"mlflow-{MLFLOW_VERSION}"

    @property
    def python(self) -> Path:
        return self.environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    @property
    def ready(self) -> bool:
        return self.python.is_file() and (self.environment / "ready").is_file()

    def directory(self, key: str) -> Path:
        return self.root / "studies" / key

    def status(self, key: str) -> dict[str, Any]:
        folder = self.directory(key)
        enabled = (folder / "enabled").is_file()
        turns = sorted(folder.glob("*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)
        with self._lock:
            installing = self._installing
        error = (self.root / "setup-failed").is_file()
        state = (
            "ready" if self.ready else "installing" if installing else "failed" if error or enabled else "off"
        )
        return {
            "enabled": enabled,
            "setup": state,
            "export_problem": (self.root / "export-failed").is_file(),
            "turns": [
                {
                    "id": turn.stem,
                    "at": int(turn.stat().st_mtime),
                    "exported": turn.with_suffix(".mlflow").is_file(),
                }
                for turn in turns
            ],
        }

    def configure(self, key: str, enabled: bool) -> None:
        flag = self.directory(key) / "enabled"
        if not enabled:
            flag.unlink(missing_ok=True)
            return
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        flag.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        atomic_text(flag, "enabled\n")
        if self.ready:
            self.schedule_export()
            return
        with self._lock:
            if not self._installing:
                self._installing = True
                threading.Thread(target=self._install, daemon=True).start()

    def _install(self) -> None:
        try:
            with file_updates(self.root / "setup-lock"):
                if not self.ready:
                    log = self.root / "setup.log"
                    with log.open("w", encoding="utf-8") as output:
                        subprocess.run(
                            [sys.executable, "-m", "venv", str(self.environment)],
                            stdout=output,
                            stderr=subprocess.STDOUT,
                            check=True,
                            timeout=120,
                        )
                        subprocess.run(
                            [
                                str(self.python),
                                "-m",
                                "pip",
                                "install",
                                "--disable-pip-version-check",
                                "--no-input",
                                f"mlflow=={MLFLOW_VERSION}",
                            ],
                            stdout=output,
                            stderr=subprocess.STDOUT,
                            check=True,
                            timeout=900,
                        )
                        subprocess.run(
                            [str(self.python), "-c", "import mlflow"],
                            stdout=output,
                            stderr=subprocess.STDOUT,
                            check=True,
                            timeout=60,
                            env=self._local_env(),
                        )
                    atomic_text(self.environment / "ready", f"{MLFLOW_VERSION}\n")
                (self.root / "setup-failed").unlink(missing_ok=True)
        except (OSError, subprocess.SubprocessError):
            atomic_text(self.root / "setup-failed", "MLflow setup could not finish.\n")
        finally:
            with self._lock:
                self._installing = False
        self.schedule_export()

    @contextmanager
    def capture(self, path: str, prompt: str) -> Iterator[Turn | None]:
        try:
            # With tracing off, avoid opening the ledger on every turn.
            if not (self.root / "studies").is_dir():
                yield_from = None
            else:
                kernel = Kernel.open(path)
                try:
                    yield_from = self.directory(study_key(kernel))
                finally:
                    kernel.store.close()
            if yield_from is None or not (yield_from / "enabled").is_file():
                stream = None
            else:
                # Close explicitly before publishing the turn on every exit.
                stream = NamedTemporaryFile(  # noqa: SIM115
                    mode="w",
                    encoding="utf-8",
                    errors="replace",
                    dir=yield_from,
                    prefix=".turn-",
                    delete=False,
                )
        except (OSError, KernelError, StoreError):
            stream = None
        if stream is None:
            yield None
            return
        temporary = Path(stream.name)
        turn = Turn(stream)
        try:
            turn.write({"type": "prompt", "text": prompt})
            yield turn
        finally:
            try:
                stream.close()
                if not turn.failed:
                    temporary.replace(temporary.with_name(uuid4().hex + ".jsonl"))
            except OSError:
                pass
            finally:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
            self.schedule_export()

    def read(self, key: str, turn: str) -> list[dict[str, Any]]:
        if len(turn) != 32 or any(char not in "0123456789abcdef" for char in turn):
            raise FileNotFoundError
        return read_events(self.directory(key) / f"{turn}.jsonl")

    def _local_env(self) -> dict[str, str]:
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith(("MLFLOW_", "OTEL_")) and name not in {"PYTHONHOME", "PYTHONPATH"}
        }
        env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
        env["MLFLOW_DISABLE_TELEMETRY"] = "true"
        env["MLFLOW_ENABLE_ASYNC_TRACE_LOGGING"] = "false"
        env["MLFLOW_DISABLE_AGENT_HINT"] = "1"
        return env

    def schedule_export(self) -> None:
        if not self.ready:
            return
        with self._lock:
            self._queued = True
            if not self._exporting:
                self._exporting = True
                threading.Thread(target=self._export, daemon=True).start()

    def _export(self) -> None:
        while True:
            with self._lock:
                if not self._queued:
                    self._exporting = False
                    return
                self._queued = False
            try:
                with file_updates(self.root / "export-lock"):
                    with (self.root / "export.log").open("w", encoding="utf-8") as log:
                        subprocess.run(
                            [str(self.python), "-m", "arf_kernel.trace_export", str(self.root)],
                            cwd=self.root,
                            env=self._local_env(),
                            stdout=log,
                            stderr=subprocess.STDOUT,
                            timeout=180,
                            check=True,
                        )
                    (self.root / "export-failed").unlink(missing_ok=True)
            except (OSError, subprocess.SubprocessError):
                try:
                    atomic_text(self.root / "export-failed", "Some detailed turns are waiting for export.\n")
                except OSError:
                    pass


def read_events(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]
