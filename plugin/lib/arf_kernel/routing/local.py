"""Loopback worker for ARF-approved Ollama and vLLM chat-completion models.

Use one instance per approved provider endpoint. The caller owns model discovery,
authorization, tool capability testing, and the role-bound command broker.
"""

from __future__ import annotations

import http.client
import json
import math
from typing import Any

from .models import Hold, Outcome, WorkRequest
from .schema import matches, tools

MAX_REQUEST = 12 * 1024 * 1024
MAX_RESPONSE = 4 * 1024 * 1024
MAX_CALLS_PER_MESSAGE = 8
MAX_ARGUMENTS = 256 * 1024
Json = dict[str, Any]


class LocalWorkerError(Hold):
    """A local inference request must be held for attention."""


def _unique(pairs: list[tuple[str, Any]]) -> Json:
    result: Json = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def _reject_number(_: str) -> None:
    raise ValueError("Invalid JSON number")


def _decode(raw: str | bytes) -> Json:
    try:
        parsed = json.loads(raw, object_pairs_hook=_unique, parse_constant=_reject_number)
        if isinstance(parsed, dict):
            return parsed
    except (RecursionError, UnicodeError, ValueError):
        pass
    raise LocalWorkerError("The local model returned malformed JSON.")


def _encode(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    except (RecursionError, TypeError, ValueError):
        raise LocalWorkerError("Local messages must contain valid JSON data.") from None


def _unpack(reply: Json, model: str) -> tuple[str, list[Json]]:
    if reply.get("model") != model:
        raise LocalWorkerError("The local server did not confirm the requested model. Check its served name.")
    choices = reply.get("choices")
    if (
        reply.get("error") is not None
        or not isinstance(choices, list)
        or len(choices) != 1
        or not isinstance(choices[0], dict)
    ):
        raise LocalWorkerError("Expected one local model reply.")
    message = choices[0].get("message")
    reason = choices[0].get("finish_reason")
    if (
        reason not in ("stop", "tool_calls")
        or not isinstance(message, dict)
        or message.get("role") != "assistant"
        or message.get("function_call") is not None
        or message.get("refusal")
    ):
        raise LocalWorkerError("The local reply was interrupted or incomplete.")
    content = message.get("content")
    if content is None:
        content = ""
    calls = message.get("tool_calls")
    if calls is None:
        calls = []
    if not isinstance(content, str) or not isinstance(calls, list):
        raise LocalWorkerError("Invalid local message format.")
    if not calls and (reason != "stop" or not content.strip()):
        raise LocalWorkerError("The local model returned no final answer.")
    return content, calls


def _plan(calls: list[Json], definitions: dict[str, Json], seen: set[str]) -> list[tuple[str, str, Json]]:
    """Validate the entire batch before the first call is eligible for execution."""
    plan = []
    for item in calls:
        if not isinstance(item, dict) or item.get("type") != "function":
            raise LocalWorkerError("Use a structured function call.")
        token = item.get("id")
        fn = item.get("function")
        if (
            not isinstance(token, str)
            or not token.strip()
            or len(token) > 256
            or token in seen
            or not isinstance(fn, dict)
        ):
            raise LocalWorkerError("A local tool call was invalid or repeated.")
        seen.add(token)
        name, args = fn.get("name"), fn.get("arguments")
        if not isinstance(name, str) or name not in definitions:
            raise LocalWorkerError("The model requested a tool unavailable to this role.")
        if isinstance(args, str):
            args = _decode(args)
        if (
            not isinstance(args, dict)
            or len(_encode(args)) > MAX_ARGUMENTS
            or not matches(args, definitions[name]["parameters"])
        ):
            raise LocalWorkerError("The local model supplied invalid tool arguments.")
        plan.append((token, name, args))
    return plan


class LocalWorker:
    """Dispatch a single role via a fixed local server without proxy, redirect or retry."""

    def __init__(self, port: int, api_key: str = "", *, timeout: float = 45, max_steps: int = 48) -> None:
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Select a valid local port.")
        if not isinstance(api_key, str) or any(not 33 <= ord(ch) <= 126 for ch in api_key):
            raise ValueError("Invalid local API credential.")
        if (
            type(timeout) not in (int, float)
            or timeout <= 0
            or timeout > 2**31 - 1
            or not math.isfinite(timeout)
        ):
            raise ValueError("Select a finite positive timeout.")
        if type(max_steps) is not int or not 1 <= max_steps <= 48:
            raise ValueError("Select a step budget between 1 and 48.")
        self._port = port
        self._api_key = api_key
        self._timeout = timeout
        self._max_steps = max_steps

    @property
    def binding(self) -> str:
        return f"127.0.0.1:{self._port}"

    def _post(self, packet: Json) -> Json:
        body = _encode(packet).encode("ascii")
        if len(body) > MAX_REQUEST:
            raise LocalWorkerError("The local context is too large. Resume with a shorter handoff.")
        headers = {"Content-Type": "application/json", "Accept": "application/json", "Connection": "close"}
        if self._api_key:
            headers["Authorization"] = "Bearer " + self._api_key
        connection = http.client.HTTPConnection("127.0.0.1", self._port, timeout=self._timeout)
        try:
            connection.request("POST", "/v1/chat/completions", body, headers)
            response = connection.getresponse()
            if response.status != 200:
                raise LocalWorkerError(
                    f"Local model returned HTTP {response.status}. Check the model and service."
                )
            size = response.length
            if size is not None and size > MAX_RESPONSE:
                raise LocalWorkerError("The local response exceeded the size limit.")
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE or (size is not None and len(raw) != size):
                raise LocalWorkerError("The local response was incomplete or too large.")
        except (OSError, http.client.HTTPException, OverflowError, ValueError):
            raise LocalWorkerError(
                "The local inference service failed. Check its port and availability."
            ) from None
        finally:
            connection.close()
        return _decode(raw)

    def __call__(self, request: WorkRequest) -> Outcome:
        host, model = request.target.host, request.target.model
        if host not in ("ollama", "vllm") or not isinstance(model, str) or not model.strip():
            raise LocalWorkerError("Choose an explicit local Ollama or vLLM model.")
        definitions = tools(request)
        messages: list[Json] = [
            {"role": "system", "content": request.instructions},
            {"role": "user", "content": request.prompt},
        ]
        packet: Json = {"model": model, "messages": messages, "stream": False, "max_tokens": 4096}
        if definitions:
            packet["tools"] = [{"type": "function", "function": fn} for fn in definitions.values()]
        seen: set[str] = set()
        for step in range(self._max_steps):
            request.check()
            reply = self._post(packet)
            request.check()
            text, calls = _unpack(reply, model)
            if not calls:
                return Outcome(text=text, reported_model=reply["model"], reported_host=host)
            if (
                len(calls) > MAX_CALLS_PER_MESSAGE
                or len(seen) + len(calls) > self._max_steps
                or step + 1 >= self._max_steps
            ):
                raise LocalWorkerError("Local step budget exhausted. Reconcile work before resuming.")
            plan = _plan(calls, definitions, seen)
            messages.append(
                {
                    "role": "assistant",
                    "content": text,
                    "tool_calls": [
                        {
                            "id": token,
                            "type": "function",
                            "function": {"name": name, "arguments": _encode(args)},
                        }
                        for token, name, args in plan
                    ],
                }
            )
            for token, name, args in plan:
                request.check()
                try:
                    ok, output = request.call(name, args)
                except Hold:
                    raise
                except Exception:
                    raise LocalWorkerError("The role broker stopped this task. Check its state.") from None
                if type(ok) is not bool or not isinstance(output, str):
                    raise LocalWorkerError("The role broker returned an invalid tool result.")
                messages.append(
                    {"role": "tool", "tool_call_id": token, "content": _encode({"ok": ok, "text": output})}
                )
        raise LocalWorkerError("Local step budget exhausted.")
