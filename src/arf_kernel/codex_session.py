"""Run a study turn on the installed Codex host with ARF-owned tools."""

from __future__ import annotations

import contextlib
import os
import shlex
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from . import codex_host
from .codex_rpc import AppServer, ProtocolError, RequestError
from .codex_tools import StudyTools, instructions, short, tools

Publish = Callable[[dict[str, Any]], None]
SIGN_IN = f"Open a terminal and run {codex_host.LOGIN}. Then return to Research Framework and send your message again."
MISSING_THREAD = ("not found", "no rollout", "unknown thread", "does not exist")


class Stop:
    def __init__(self) -> None:
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.children: set[subprocess.Popen[bytes]] = set()

    def cancel(self) -> None:
        with self.lock:
            self.stopped.set()
            for proc in self.children:
                with contextlib.suppress(OSError):
                    proc.terminate()

    @contextlib.contextmanager
    def watching(self, server: AppServer) -> Iterator[None]:
        with self.lock:
            if self.stopped.is_set():
                raise ProtocolError("The session was stopped.")
            self.children.add(server.proc)
        try:
            yield
        finally:
            with self.lock:
                self.children.discard(server.proc)


def _same_study(reported: Any, root: Path) -> bool:
    if not isinstance(reported, str) or not (path := Path(reported)).is_absolute():
        return False
    try:
        # The Windows host can return an extended-length or short DOS name for the same directory.
        return path.samefile(root) if os.name == "nt" else path.resolve() == root
    except (OSError, RuntimeError, ValueError):
        return False


def _thread(
    server: AppServer,
    root: Path,
    role: str,
    session: str | None,
    model: str,
) -> tuple[str, str]:
    account = server.call("account/read", {"refreshToken": False})
    if account.get("requiresOpenaiAuth") is True and not account.get("account"):
        raise ProtocolError(SIGN_IN)
    read = server.call("config/read", {"cwd": str(root), "includeLayers": False}).get("config")
    if not isinstance(read, dict) or not isinstance(read.get("features"), dict):
        raise ProtocolError("Codex did not report its tool settings. Update Codex and try again.")
    if any(read["features"].get(name) is not False for name in ("shell_tool", "apps", "plugins")):
        raise ProtocolError("Codex did not accept the ARF tool settings for this study.")
    other = read.get("mcp_servers") or {}
    if not isinstance(other, dict):
        raise ProtocolError("Codex returned unreadable tool settings.")
    params: dict[str, Any] = {
        "cwd": str(root),
        "approvalPolicy": "never",
        "sandbox": "read-only",
        "developerInstructions": instructions(role),
        "config": {"mcp_servers": {name: {"enabled": False} for name in other}},
    }
    if model:
        params["model"] = model
    if session:
        params.update({"threadId": session, "excludeTurns": True})
        reply = server.call("thread/resume", params, timeout=30)
    else:
        params.update(
            {
                "dynamicTools": tools(role),
                "ephemeral": role != "research-lead",
                "allowProviderModelFallback": False,
            }
        )
        reply = server.call("thread/start", params, timeout=30)
    sandbox, thread = reply.get("sandbox"), reply.get("thread")
    if (
        reply.get("approvalPolicy") != "never"
        or not isinstance(sandbox, dict)
        or sandbox.get("type") != "readOnly"
        or sandbox.get("networkAccess")
        or not isinstance(thread, dict)
        or not isinstance(thread.get("id"), str)
        or not thread["id"]
        or not _same_study(reply.get("cwd"), root)
    ):
        raise ProtocolError("Codex did not open the study with the expected permissions.")
    if model and reply.get("model") != model:
        raise ProtocolError("Codex could not use the selected model. Choose another model under Settings.")
    external = server.call("mcpServerStatus/list", {"threadId": thread["id"], "limit": 25})
    if external.get("data") != [] or external.get("nextCursor"):
        raise ProtocolError("Codex still exposes external tools in this session. Check its tool settings.")
    return thread["id"], str(reply.get("model") or model)


def _assistant(text: str, parent: str | None) -> dict[str, Any]:
    return {
        "type": "assistant",
        "parent_tool_use_id": parent,
        "message": {"content": [{"type": "text", "text": text}]},
    }


class Turn:
    def __init__(self, program: str, root: Path, model: str, stopped: Stop, publish: Publish) -> None:
        self.program = program
        self.root = root.resolve()
        self.model = model
        self.stopped = stopped
        self.publish = publish

    def run(self, prompt: str, session: str | None) -> tuple[bool, bool, bool]:
        try:
            okay, _ = self._run("research-lead", prompt, session, None)
            return okay, self.stopped.stopped.is_set(), False
        except RequestError as exc:
            if exc.method == "thread/resume" and any(term in str(exc).casefold() for term in MISSING_THREAD):
                return False, False, True
            self._error(str(exc))
        except FileNotFoundError:
            self._error(codex_host.MISSING)
        except (OSError, ProtocolError, subprocess.SubprocessError) as exc:
            self._error(str(exc))
        return False, self.stopped.stopped.is_set(), False

    def _error(self, detail: str) -> None:
        if self.stopped.stopped.is_set():
            self.publish({"type": "system", "subtype": "arf-note", "message": "You stopped the session."})
        else:
            self.publish(
                {
                    "type": "system",
                    "subtype": "arf-note",
                    "message": f"Codex could not finish this turn. {detail[:500]}",
                }
            )

    def _tool(
        self,
        server: AppServer,
        message: dict[str, Any],
        thread: str,
        role: str,
        parent: str | None,
    ) -> None:
        params = message.get("params")
        if (
            message.get("method") != "item/tool/call"
            or not isinstance(params, dict)
            or params.get("threadId") != thread
            or params.get("namespace") not in (None, "")
        ):
            server.refuse(message)
            return
        tool, arguments, key = params.get("tool"), params.get("arguments"), params.get("callId")
        if not isinstance(tool, str) or not isinstance(key, str) or self.stopped.stopped.is_set():
            server.refuse(message)
            return
        given = arguments if isinstance(arguments, dict) else {}
        name = {
            "arf_read_file": "Read",
            "arf_list_files": "Glob",
            "arf_write_file": "Write",
            "arf_assign_team": "Agent",
            "arf_command": "Bash",
        }.get(tool, tool)
        trace_args: dict[str, Any] = {}
        if name == "Write":
            trace_args = {"file_path": given.get("path", "")}
        elif name == "Bash":
            args = given.get("args")
            trace_args = (
                {"command": shlex.join(["arf", *args])[:2000]}
                if isinstance(args, list) and all(isinstance(word, str) for word in args)
                else {}
            )
        elif name == "Agent":
            trace_args = {"subagent_type": given.get("role"), "description": str(given.get("task", ""))[:120]}
        self.publish(
            {
                "type": "assistant",
                "parent_tool_use_id": parent,
                "message": {"content": [{"type": "tool_use", "name": name, "id": key, "input": trace_args}]},
            }
        )

        def delegate(team: str, task: str) -> tuple[bool, str]:
            try:
                return self._run(team, task, None, key)
            except (OSError, ProtocolError, subprocess.SubprocessError) as exc:
                return False, f"The {team} could not finish its work. {str(exc)[:350]}"

        checked = StudyTools(self.root, role, delegate if role == "research-lead" else None)
        okay, output = checked.call(tool, arguments)
        self.publish(
            {
                "type": "user",
                "parent_tool_use_id": parent,
                "message": {
                    "content": [
                        {"type": "tool_result", "tool_use_id": key, "content": output, "is_error": not okay},
                    ]
                },
            }
        )
        server.send(
            {
                "id": message["id"],
                "result": {
                    "success": okay,
                    "contentItems": [{"type": "inputText", "text": output or "Done."}],
                },
            }
        )

    def _run(self, role: str, prompt: str, session: str | None, parent: str | None) -> tuple[bool, str]:
        if self.stopped.stopped.is_set():
            raise ProtocolError("The session was stopped.")
        # A role owns a separate conversation and only its own ARF command identity.
        with AppServer(self.program, self.root) as server, self.stopped.watching(server):
            thread, model = _thread(server, self.root, role, session, self.model)
            if parent is None:
                self.publish({"type": "system", "subtype": "init", "session_id": thread, "model": model})
            output: list[str] = []
            completion: dict[str, Any] = {}

            def event(data: dict[str, Any]) -> None:
                if "id" in data and "method" in data:
                    self._tool(server, data, thread, role, parent)
                    return
                params = data.get("params")
                if not isinstance(params, dict) or params.get("threadId") != thread:
                    return
                if data.get("method") == "item/completed":
                    item = params.get("item")
                    if (
                        isinstance(item, dict)
                        and item.get("type") == "agentMessage"
                        and isinstance(item.get("text"), str)
                    ):
                        message = item["text"].strip()
                        if message:
                            output.append(message)
                            self.publish(_assistant(message, parent))
                elif data.get("method") == "turn/completed" and isinstance(params.get("turn"), dict):
                    completion.update(params["turn"])

            server.call(
                "turn/start", {"threadId": thread, "input": [{"type": "text", "text": prompt}]}, events=event
            )
            deadline = time.monotonic() + 900
            while not completion:
                event(server.receive(deadline))
            okay = completion.get("status") == "completed"
            error = completion.get("error")
            message = (
                error.get("message") if isinstance(error, dict) else "The turn ended before it completed."
            )
            if not okay and parent is None:
                self._error(str(message))
            return okay, short(
                "\n\n".join(output) if output else "The team returned no written report."
            ) if okay else str(message)[:500]
