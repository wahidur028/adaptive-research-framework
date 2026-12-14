"""Bounded stdio transport for the installed Codex App Server."""

from __future__ import annotations

import json
import queue
import subprocess
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from types import TracebackType
from typing import Any

from . import __version__, codex_host

LIMIT = 12 * 1024 * 1024
DISABLED = (
    "shell_tool",
    "apps",
    "plugins",
    "remote_plugin",
    "hooks",
    "skill_mcp_dependency_install",
    "multi_agent",
    "multi_agent_v2",
    "goals",
)


class ProtocolError(Exception):
    pass


class RequestError(ProtocolError):
    def __init__(self, method: str, message: str) -> None:
        super().__init__(message)
        self.method = method


class AppServer:
    def __init__(self, program: str, cwd: Path | None = None) -> None:
        program = codex_host.require(program)
        args = [program, "app-server"]
        for feature in DISABLED:
            args.extend(("-c", f"features.{feature}=false"))
        self.proc = subprocess.Popen(
            args,
            cwd=cwd,
            env=codex_host.environment(program),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.inbox: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.number = 0
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.call(
                "initialize",
                {
                    "clientInfo": {"name": "arf-research-framework", "version": __version__},
                    "capabilities": {"experimentalApi": True},
                },
            )
            self.send({"method": "initialized"})
        except BaseException:
            self.close()
            raise

    def _read(self) -> None:
        assert self.proc.stdout is not None
        try:
            with self.proc.stdout as stream:
                while line := stream.readline(LIMIT + 1):
                    if len(line) > LIMIT:
                        break
                    try:
                        data = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(data, dict):
                        self.inbox.put(data)
        except OSError:
            pass
        finally:
            self.inbox.put(None)

    def send(self, message: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(message).encode("utf-8") + b"\n")
        self.proc.stdin.flush()

    def receive(self, deadline: float) -> dict[str, Any]:
        try:
            data = self.inbox.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty as exc:
            raise ProtocolError("Codex did not respond in time.") from exc
        if data is None:
            raise ProtocolError("Codex closed its connection.")
        return data

    def call(
        self,
        method: str,
        params: dict[str, Any],
        *,
        timeout: float = 12,
        events: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        self.number += 1
        identifier = self.number
        self.send({"id": identifier, "method": method, "params": params})
        deadline = time.monotonic() + timeout
        while True:
            data = self.receive(deadline)
            if "method" not in data and data.get("id") == identifier:
                if isinstance(error := data.get("error"), dict):
                    raise RequestError(method, str(error.get("message", "Codex refused the request."))[:500])
                if isinstance(result := data.get("result"), dict):
                    return result
                raise ProtocolError(f"Codex returned an unreadable response to {method}.")
            if events is not None:
                events(data)
            elif "id" in data and "method" in data:
                self.refuse(data)

    def refuse(self, message: dict[str, Any]) -> None:
        self.send(
            {"id": message["id"], "error": {"code": -32601, "message": "This request is unavailable in ARF."}}
        )

    def close(self) -> None:
        with suppress(OSError):
            self.proc.terminate()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        if self.proc.stdin:
            with suppress(OSError):
                self.proc.stdin.close()

    def __enter__(self) -> AppServer:
        return self

    def __exit__(
        self,
        _: type[BaseException] | None,
        _error: BaseException | None,
        _trace: TracebackType | None,
    ) -> None:
        self.close()
