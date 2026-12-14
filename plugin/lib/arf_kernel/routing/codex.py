"""One-use Codex worker. Only ARF dynamic tools may access the study.

Requires an existing ChatGPT login and an app-server that reports isolation,
including an explicitly empty environment list. Never use a key or retry a turn.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from . import worker_process as pipe
from .models import Hold, Outcome, Unavailable, WorkRequest
from .schema import matches, tools

Json = dict[str, Any]
_LIMIT = 8 * 1024 * 1024
_NAMESPACE = "arf"
_DISABLED = (
    "shell_tool",
    "multi_agent",
    "multi_agent_v2",
    "code_mode",
    "code_mode_host",
    "code_mode_only",
    "code_mode_only_strict_3p_tools",
    "computer_use",
    "apps",
    "plugins",
    "hooks",
    "remote_plugin",
    "memories",
    "remote_control",
)
_CONFIG = (
    'sandbox_mode="read-only"',
    'approval_policy="never"',
    'web_search="disabled"',
    'model_provider="openai"',
    'history.persistence="none"',
    "mcp_servers={}",
    "notify=[]",
    "project_doc_max_bytes=0",
    "tools.experimental_request_user_input.enabled=false",
    "features.sleep_tool=false",
    "features.multi_agent_v2={enabled=false,disable_native_tools=true}",
    "features.code_mode_host={enabled=false,disable_in_process_fallback=true}",
    # A model can require code-mode-only tool presentation regardless of
    # feature toggles. Give only this worker's broker a direct namespace.
    # A second boolean override would replace the table and lose this option.
    f'features.code_mode={{enabled=false,direct_only_tool_namespaces=["{_NAMESPACE}"]}}',
    *(
        f"features.{flag}=false"
        for flag in _DISABLED
        if flag not in ("code_mode", "code_mode_host", "multi_agent_v2")
    ),
)
_ISOLATION = (
    "Codex did not confirm an isolated ARF worker. Check its version, tools and account configuration."
)
_UNEXPECTED = "Codex returned an unexpected app-server message. Check the study before resuming."
_IDENTITY = "The Codex model or account changed. Reconcile open work before resuming."
_TIMEOUT = "Codex stopped responding. Check task and run records before resuming."


def _object(pairs: list[tuple[str, Any]]) -> Json:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise Hold(_UNEXPECTED)
    return value


def _dict(value: Any) -> Json:
    if not isinstance(value, dict):
        raise Hold(_UNEXPECTED)
    return value


def _sandbox(policy: Any) -> bool:
    return (
        isinstance(policy, dict)
        and policy.get("type") == "readOnly"
        and policy.get("networkAccess", False) is False
    )


class _Session:
    """One dedicated stdio stream. Bound both directions and poll cancellation while waiting."""

    def __init__(self, process: pipe.Worker, cwd: str, timeout: float, check: Callable[[], None]):
        self.cwd = cwd
        self.worker = process
        self.pending = bytearray()
        self.deadline = time.monotonic() + timeout
        self.check = check
        self.next_poll = 0.0
        self.counter = 0
        self.thread = self.turn = self.model = ""
        self.seen: set[str] = set()

    def _interval(self) -> float:
        # A response may stream thousands of deltas. Poll at a bounded rate.
        if time.monotonic() >= self.next_poll:
            self.check()
            self.next_poll = time.monotonic() + 0.25
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Hold(_TIMEOUT)
        return min(remaining, 0.25)

    def send(self, message: Json) -> None:
        self.check()
        packet = memoryview(json.dumps(message, allow_nan=False).encode("ascii") + b"\n")
        if len(packet) > _LIMIT:
            raise Hold("The Codex message exceeded the size limit. Shorten the handoff.")
        self.worker.write(packet, self._interval)

    def read(self) -> Json:
        while b"\n" not in self.pending:
            if len(self.pending) > _LIMIT:
                raise Hold(_UNEXPECTED)
            chunk = self.worker.read(self._interval)
            if not chunk:
                raise Hold(_UNEXPECTED)
            self.pending.extend(chunk)
        raw, _, self.pending = self.pending.partition(b"\n")
        if len(raw) > _LIMIT or time.monotonic() >= self.deadline:
            raise Hold(_TIMEOUT if len(raw) <= _LIMIT else _UNEXPECTED)
        obj = _dict(json.loads(raw.decode("utf-8"), object_pairs_hook=_object))
        if "method" in obj:
            method = obj["method"]
            if "id" in obj and (method != "item/tool/call" or not self.turn):
                # Reject approval, authentication, elicitation and all unknown server requests.
                self.send(
                    {"id": obj["id"], "error": {"code": -32601, "message": "Unavailable to an ARF worker"}}
                )
                raise Hold(_ISOLATION)
            if method in {"model/rerouted", "thread/environment/connected"} or (
                self.model and method in {"account/updated", "account/gatewayOAuth/changed"}
            ):
                raise Hold(_IDENTITY)
            if method == "error" and self.turn:
                details = _dict(obj.get("params"))
                failure = details.get("error")
                if (
                    details.get("threadId") == self.thread
                    and details.get("turnId") == self.turn
                    and details.get("willRetry") is False
                    and isinstance(failure, dict)
                    and failure.get("codexErrorInfo") in ("usageLimitExceeded", "serverOverloaded")
                ):
                    raise Unavailable("Codex reported a capacity or usage limit.")
            if method in {"error", "turn/diff/updated"}:
                raise Hold("Codex interrupted the turn. Inspect unresolved tasks before continuing.")
            if self.model and method in {"thread/started", "turn/started", "turn/completed"}:
                kind = method.split("/", 1)[0]
                snapshot = _dict(_dict(obj.get("params")).get(kind))
                if (
                    snapshot.get("model", self.model) != self.model
                    or snapshot.get("modelProvider", "openai") != "openai"
                ):
                    raise Hold(_IDENTITY)
                if kind == "thread" and (
                    snapshot.get("environments") != [] or (self.thread and snapshot.get("id") != self.thread)
                ):
                    raise Hold(_ISOLATION)
            if method == "thread/settings/updated" and self.model:
                settings = _dict(_dict(obj.get("params")).get("threadSettings"))
                if settings.get("model") != self.model or settings.get("modelProvider") != "openai":
                    raise Hold(_IDENTITY)
                if (
                    settings.get("approvalPolicy") != "never"
                    or settings.get("environments") != []
                    or not _sandbox(settings.get("sandboxPolicy"))
                    or not pipe.same_directory(settings.get("cwd"), self.cwd)
                ):
                    raise Hold(_ISOLATION)
        return obj

    def rpc(self, method: str, **params: Any) -> Json:
        self.counter += 1
        self.send({"id": self.counter, "method": method, "params": params})
        while True:
            frame = self.read()
            if "method" in frame:
                if frame["method"] in ("item/started", "item/completed", "turn/completed"):
                    raise Hold(_UNEXPECTED)
                continue
            if type(frame.get("id")) is not int or frame["id"] != self.counter or "error" in frame:
                raise Hold("Codex refused the app-server request. Check its version and sign-in.")
            return _dict(frame.get("result"))

    def account(self) -> str:
        state = self.rpc("account/read", refreshToken=False)
        account = _dict(state.get("account") or {})
        if account.get("type") != "chatgpt" or state.get("requiresOpenaiAuth") is not True:
            raise Hold("Hybrid Codex requires ChatGPT sign-in. API key accounts are unavailable.")
        user = state.get("userId") or account.get("email")
        workspace = _dict(state.get("workspaceRouting") or {}).get("chatgptAccountId") or account.get(
            "workspaceName"
        )
        if not isinstance(user, str) or not user.strip():
            raise Hold("Codex did not identify the signed-in account.")
        return "codex:" + hashlib.sha256(json.dumps([user, workspace]).encode()).hexdigest()

    def initialize(self) -> str:
        self.rpc(
            "initialize",
            clientInfo={"name": "arf_routing", "version": "1.0.0"},
            capabilities={"experimentalApi": True},
        )
        self.send({"method": "initialized", "params": {}})
        config = _dict(self.rpc("config/read", cwd=self.cwd, includeLayers=False).get("config"))
        if (
            config.get("model_provider") != "openai"
            or config.get("web_search") != "disabled"
            or config.get("notify")
            or config.get("mcp_servers")
            or config.get("openai_base_url")
            or config.get("chatgpt_base_url")
            not in (None, "https://chatgpt.com/backend-api/", "https://chatgpt.com/backend-api")
            or "openai" in _dict(config.get("model_providers") or {})
        ):
            raise Hold(_ISOLATION)
        features = self.rpc("experimentalFeature/list", limit=500)
        disabled = {row.get("name") for row in features.get("data", []) if row.get("enabled") is False}
        if not set(_DISABLED) <= disabled:
            raise Hold(_ISOLATION)
        return self.account()

    def start(self, request: WorkRequest, binding: str) -> None:
        self.model = request.target.model
        dynamic = []
        instructions = request.instructions
        if request.tools:
            instructions += (
                "\nThe role functions are direct tools in the arf namespace. "
                "Call them directly. Do not use a code interpreter or simulate a tool result."
            )
            dynamic.append(
                {
                    "type": "namespace",
                    "name": _NAMESPACE,
                    "description": "Direct, role-checked ARF functions for this assignment only.",
                    "tools": [
                        {
                            "type": "function",
                            "name": t["name"],
                            "description": t["description"],
                            "inputSchema": t["inputSchema"],
                            "deferLoading": False,
                        }
                        for t in request.tools
                    ],
                }
            )
        result = self.rpc(
            "thread/start",
            cwd=self.cwd,
            ephemeral=True,
            approvalPolicy="never",
            sandbox="read-only",
            environments=[],
            runtimeWorkspaceRoots=[],
            modelProvider="openai",
            model=self.model,
            allowProviderModelFallback=False,
            developerInstructions=instructions,
            dynamicTools=dynamic,
        )
        thread = _dict(result.get("thread"))
        self.thread = thread.get("id", "")
        if (
            result.get("model") != self.model
            or result.get("modelProvider") != "openai"
            or (thread.get("model") != self.model or thread.get("modelProvider") != "openai")
        ):
            raise Hold(_IDENTITY)
        if (
            not isinstance(self.thread, str)
            or not self.thread
            or thread.get("ephemeral") is not True
            or thread.get("environments") != []
            or result.get("runtimeWorkspaceRoots") != []
            or result.get("instructionSources") != []
            or result.get("approvalPolicy") != "never"
            or not pipe.same_directory(result.get("cwd"), self.cwd)
            or not _sandbox(result.get("sandbox"))
        ):
            raise Hold(_ISOLATION)
        mcp = self.rpc("mcpServerStatus/list", threadId=self.thread, limit=1)
        if mcp.get("data") != [] or mcp.get("nextCursor"):
            raise Hold(_ISOLATION)
        if self.account() != binding:
            raise Hold(_IDENTITY)
        turn = self.rpc(
            "turn/start",
            threadId=self.thread,
            model=self.model,
            environments=[],
            input=[{"type": "text", "text": request.prompt}],
        )
        self.turn = _dict(turn.get("turn")).get("id", "")
        if not isinstance(self.turn, str) or not self.turn:
            raise Hold(_UNEXPECTED)

    def run(self, request: WorkRequest, max_calls: int) -> Outcome:
        definitions = tools(request)
        answer = ""
        while True:
            frame = self.read()
            method = frame.get("method")
            params = _dict(frame.get("params", {}))
            if (
                params.get("threadId", self.thread) != self.thread
                or params.get("turnId", self.turn) != self.turn
            ):
                raise Hold(_UNEXPECTED)
            if method == "item/tool/call":
                name, args, key = params.get("tool"), params.get("arguments"), params.get("callId")
                if (
                    type(frame.get("id")) not in (int, str)
                    or params.get("namespace") != _NAMESPACE
                    or params.get("threadId") != self.thread
                    or params.get("turnId") != self.turn
                    or not isinstance(key, str)
                    or not key
                    or key in self.seen
                    or len(self.seen) >= max_calls
                    or not isinstance(name, str)
                    or name not in definitions
                    or not isinstance(args, dict)
                    or not matches(args, definitions[name]["parameters"])
                ):
                    raise Hold("Unexpected, repeated or excessive Codex tool call. Review the task log.")
                self.seen.add(key)
                request.check()
                ok, text = request.call(name, args)
                request.check()
                if type(ok) is not bool or not isinstance(text, str):
                    raise Hold(_UNEXPECTED)
                self.send(
                    {
                        "id": frame["id"],
                        "result": {"success": ok, "contentItems": [{"type": "inputText", "text": text}]},
                    }
                )
            elif method in ("item/started", "item/completed"):
                item = _dict(params.get("item"))
                kind = item.get("type")
                if kind not in {
                    "agentMessage",
                    "userMessage",
                    "reasoning",
                    "plan",
                    "dynamicToolCall",
                    "contextCompaction",
                    "functionCallOutput",
                }:
                    raise Hold(_ISOLATION)
                if (
                    kind == "agentMessage"
                    and method == "item/completed"
                    and item.get("phase") != "commentary"
                ):
                    if params.get("threadId") != self.thread or params.get("turnId") != self.turn:
                        raise Hold(_UNEXPECTED)
                    answer = item.get("text", "")
            elif method == "turn/completed":
                turn = _dict(params.get("turn"))
                if (
                    params.get("threadId") != self.thread
                    or turn.get("id") != self.turn
                    or turn.get("status") != "completed"
                    or turn.get("error")
                    or not isinstance(answer, str)
                    or not answer.strip()
                ):
                    raise Hold("No complete Codex response was received. Check outstanding work.")
                request.check()
                return Outcome(answer, self.model, "codex")
            elif method is None:
                raise Hold(_UNEXPECTED)


class CodexWorker:
    """Existing ChatGPT login only. Match the approved binding before sharing any study prompt."""

    def __init__(
        self,
        executable: str = "codex",
        *,
        account_binding: str = "",
        timeout: float = 600,
        max_calls: int = 80,
    ) -> None:
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Enter a positive timeout.")
        if type(max_calls) is not int or not 1 <= max_calls <= 256:
            raise ValueError("Choose a tool budget from 1 to 256.")
        self.executable, self.binding = executable, account_binding
        self.timeout, self.max_calls = timeout, max_calls

    @contextmanager
    def _open(self, check: Callable[[], None]) -> Iterator[_Session]:
        check()
        binary = pipe.executable(self.executable, "codex")
        try:
            with tempfile.TemporaryDirectory(prefix="arf-codex-") as tmp:
                directory = pipe.workspace(tmp)
                cwd = str(directory)
                env = {
                    key: os.environ[key]
                    for key in (
                        "HOME",
                        "USER",
                        "PATH",
                        "CODEX_HOME",
                        "XDG_RUNTIME_DIR",
                        "XDG_CONFIG_HOME",
                        "XDG_DATA_HOME",
                        "DBUS_SESSION_BUS_ADDRESS",
                        "LANG",
                        "LC_ALL",
                    )
                    if key in os.environ
                }
                env.update(TMPDIR=cwd, PWD=cwd)
                cmd = [
                    os.path.abspath(binary),
                    "app-server",
                    "--stdio",
                    *(arg for option in _CONFIG for arg in ("-c", option)),
                ]
                with pipe.launch(cmd, directory, env) as worker:
                    yield _Session(worker, cwd, self.timeout, check)
        except (OSError, ValueError, RecursionError, TypeError, AttributeError, KeyError):
            raise Hold(_UNEXPECTED) from None

    def discover_account(self, check: Callable[[], None] = lambda: None) -> str:
        """Local preflight only. No prompt or inference request."""
        with self._open(check) as session:
            return session.initialize()

    def __call__(self, request: WorkRequest) -> Outcome:
        if request.target.host != "codex" or not self.binding:
            raise Hold("Select the approved Codex account and model.")
        tools(request)
        with self._open(request.check) as session:
            if session.initialize() != self.binding:
                raise Hold(_IDENTITY)
            session.start(request, self.binding)
            return session.run(request, self.max_calls)
