"""Common, loopback-only inference adapter. No proxy, redirects, retries or cloud fallback."""

from __future__ import annotations

import http.client
import json
import os
import re
import secrets
import socket
import threading
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

_KEY = ""


def protect_key() -> None:
    """Take the app's credential out of the environment inherited by study commands."""
    global _KEY
    if "ARF_VLLM_API_KEY" in os.environ:
        _KEY = os.environ.pop("ARF_VLLM_API_KEY")


PORTS = {"ollama": 11434, "vllm": 8000}
LABELS = {"ollama": "Ollama", "vllm": "vLLM"}
MAX_REPLY = 4 * 1024 * 1024
MAX_CONTEXT = 120_000
MODEL = re.compile(r"[A-Za-z0-9_./][A-Za-z0-9_./:+@-]{0,254}")
Json = dict[str, Any]


class LocalError(Exception):
    """A short diagnostic safe for the page. Never include the response body or credentials."""


@dataclass(frozen=True)
class Target:
    provider: str
    port: int
    token: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if self.provider not in PORTS or type(self.port) is not int or not 1 <= self.port <= 65535:
            raise LocalError("Use Ollama or vLLM and a valid local port.")
        if self.token and (self.provider != "vllm" or not re.fullmatch(r"[!-~]{1,4096}", self.token)):
            raise LocalError("Check the server-side vLLM key.")

    @classmethod
    def configured(cls, provider: str) -> Target:
        if provider not in PORTS:
            raise LocalError("Choose Ollama or vLLM.")
        try:
            port = int(os.environ.get(f"ARF_{provider.upper()}_PORT", str(PORTS[provider])))
        except ValueError:
            raise LocalError("Check the configured local port number.") from None
        return cls(
            provider,
            port,
            os.environ.get("ARF_VLLM_API_KEY", _KEY) if provider == "vllm" else "",
        )

    @property
    def label(self) -> str:
        return f"{LABELS[self.provider]} · 127.0.0.1:{self.port}"


class Stop:
    def __init__(self) -> None:
        self.event = threading.Event()
        self._lock = threading.Lock()
        self.socket: socket.socket | None = None

    def check(self) -> None:
        if self.event.is_set():
            raise LocalError("Request cancelled. The inference server may still be finishing generation.")

    def cancel(self) -> None:
        with self._lock:
            self.event.set()
            if self.socket:
                with suppress(OSError):
                    self.socket.shutdown(socket.SHUT_RDWR)

    def bind(self, connection: http.client.HTTPConnection | None) -> None:
        with self._lock:
            if connection is not None:
                self.check()
            self.socket = connection.sock if connection else None


def request(target: Target, route: str, payload: Json | None = None, *, stop: Stop | None = None) -> Json:
    if route not in ("/api/tags", "/api/show", "/v1/models", "/v1/chat/completions"):
        raise LocalError("Unsupported inference operation.")
    stop = stop or Stop()
    timeout = 180 if route == "/v1/chat/completions" else 12
    client = http.client.HTTPConnection("127.0.0.1", target.port, timeout=timeout)
    headers = {"Accept": "application/json", "Connection": "close"}
    if target.token:
        headers["Authorization"] = "Bearer " + target.token
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(body) > 1024 * 1024:
            raise LocalError("Request too large. Shorten the context or start a fresh chat.")
        headers["Content-Type"] = "application/json"
    try:
        stop.check()
        client.connect()
        stop.bind(client)
        stop.check()
        client.request("GET" if body is None else "POST", route, body=body, headers=headers)
        with client.getresponse() as response:
            stop.check()
            status = response.status
            if status != 200:
                hint = {
                    400: "Check the model's chat template, tools and context length.",
                    401: "Check the local server's API key.",
                    403: "The local server rejected access.",
                    404: "Check the server version, selected model and port.",
                    413: "Reduce the prompt or start a new chat.",
                    422: "The server rejected the chat format or tool schema.",
                    429: "The server is busy or rate limited.",
                    503: "Wait for the model to finish loading.",
                }.get(status, "Check the local server log. Redirects are disabled.")
                raise LocalError(f"{target.label} returned HTTP {status}. {hint}")
            raw = response.read(MAX_REPLY + 1)
            if len(raw) > MAX_REPLY:
                raise LocalError("The local response exceeded the size limit.")
            stop.check()
            data = json.loads(raw)
            if not isinstance(data, dict) or "error" in data:
                raise LocalError("The endpoint did not return a valid local model response.")
            return data
    except (
        TimeoutError,
        OSError,
        http.client.HTTPException,
        ValueError,
        RecursionError,
    ) as exc:
        stop.check()
        if isinstance(exc, TimeoutError):
            raise LocalError(
                f"{target.label} timed out. Check model loading and available resources."
            ) from None
        if isinstance(exc, OSError):
            raise LocalError(
                f"Cannot reach {target.label}. Check the service and port on the ARF machine."
            ) from None
        raise LocalError("Invalid response. Check the inference service and its API version.") from None
    finally:
        stop.bind(None)
        client.close()


def allowed(provider: str, model: object) -> bool:
    return (
        isinstance(model, str)
        and bool(MODEL.fullmatch(model))
        and not (provider == "ollama" and re.search(r"(^|[/@:._-])cloud([/@:._-]|$)", model, re.IGNORECASE))
    )


def remote(row: Json) -> bool:
    return any(row.get(key) for key in ("remote_host", "remote_model", "remote", "cloud"))


def models(target: Target, stop: Stop | None = None) -> list[str]:
    ollama = target.provider == "ollama"
    data = request(target, "/api/tags" if ollama else "/v1/models", stop=stop)
    rows = data.get("models" if ollama else "data")
    if not isinstance(rows, list):
        raise LocalError("The model list is missing. Check the selected backend and version.")
    result = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = row.get("name", row.get("model")) if ollama else row.get("id")
        if isinstance(name, str) and allowed(target.provider, name) and not (ollama and remote(row)):
            result.add(name)
    return sorted(result)


def validate(target: Target, model: str, stop: Stop | None = None) -> None:
    if not allowed(target.provider, model) or model not in models(target, stop):
        raise LocalError("Choose an exact local model ID from the current list. No model was downloaded.")
    if target.provider == "ollama":
        info = request(target, "/api/show", {"model": model}, stop=stop)
        if remote(info):
            raise LocalError("This Ollama model points to another service. Choose a locally installed model.")
        capabilities = info.get("capabilities")
        if isinstance(capabilities, list) and capabilities and "completion" not in capabilities:
            raise LocalError("This model does not report text generation support.")


def complete(
    target: Target,
    model: str,
    messages: list[Json],
    *,
    stop: Stop | None = None,
    tools: list[Json] | None = None,
    limit: int = 2048,
) -> Json:
    if not allowed(target.provider, model):
        raise LocalError("Invalid local model ID.")
    if sum(len(m.get("content") or "") for m in messages) > MAX_CONTEXT:
        raise LocalError("Too much context. Start a fresh chat or reduce the selected material.")
    payload: Json = {
        "model": model,
        "messages": messages,
        "stream": False,
        "max_tokens": limit,
    }
    if tools:
        payload["tools"] = tools
        if target.provider == "vllm":
            payload["parallel_tool_calls"] = False
    reply = request(target, "/v1/chat/completions", payload, stop=stop)
    reported = reply.get("model")
    if not isinstance(reported, str) or reported != model:
        raise LocalError("Reported model differs from the selection or is missing. Refresh the model list.")
    choices = reply.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise LocalError("The local server did not return one chat response.")
    choice = choices[0]
    reason = choice.get("finish_reason")
    if reason == "length":
        raise LocalError("The model reached its output limit. Ask for a shorter answer.")
    msg = choice.get("message")
    if not isinstance(msg, dict) or msg.get("role") != "assistant" or reason not in ("stop", "tool_calls"):
        raise LocalError("The model response is incomplete or unsupported.")
    calls = msg.get("tool_calls")
    if calls or reason == "tool_calls":
        if (
            not tools
            or not isinstance(calls, list)
            or not 1 <= len(calls) <= 6
            or not all(isinstance(c, dict) for c in calls)
        ):
            raise LocalError("Unexpected tool request. No action was taken.")
        return {"model": reported, "calls": calls}
    text = msg.get("content")
    if isinstance(text, str) and text.lstrip().startswith("<think>"):
        text = text.partition("</think>")[2]
    if not isinstance(text, str) or not text.strip() or len(text) > 64000:
        raise LocalError("No usable answer. Check the chat template and reasoning token budget.")
    # Deliberately omit reasoning_content, raw server metadata and usage fields.
    return {"model": reported, "text": text.strip()}


def check(target: Target, model: str, *, test_tools: bool = False, stop: Stop | None = None) -> Json:
    """Synthetic request only. A successful probe is never permission to run a command."""
    validate(target, model, stop)
    if not test_tools:
        result = complete(
            target,
            model,
            [{"role": "user", "content": "Reply briefly with the word Ready."}],
            limit=512,
            stop=stop,
        )
        return {"model": result["model"], "chat": True, "server": target.label}
    value = secrets.token_hex(5)
    tools = [
        {
            "type": "function",
            "function": {
                "name": "echo_check",
                "description": "Echo a diagnostic value. No side effects.",
                "parameters": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                    "required": ["value"],
                },
            },
        }
    ]
    probe = {
        "role": "user",
        "content": f"Call echo_check once with value {value}. After the tool returns, reply with the value it returned.",
    }
    response = complete(
        target,
        model,
        [probe],
        limit=768,
        tools=tools,
        stop=stop,
    )
    calls = response.get("calls", [])
    call = calls[0] if len(calls) == 1 else {}
    fn = call.get("function")
    if isinstance(fn, dict) and call.get("type") == "function" and fn.get("name") == "echo_check":
        try:
            args = fn["arguments"]
            if (json.loads(args) if isinstance(args, str) else args) == {"value": value}:
                key = call.get("id") or "call_" + secrets.token_hex(10)
                if not isinstance(key, str) or not re.fullmatch(r"[\w:.-]{1,160}", key):
                    raise LocalError("The server returned an invalid tool identifier.")
                check_call = {
                    "id": key,
                    "type": "function",
                    "function": {"name": "echo_check", "arguments": json.dumps({"value": value})},
                }
                answer = complete(
                    target,
                    model,
                    [
                        probe,
                        {"role": "assistant", "content": "", "tool_calls": [check_call]},
                        {"role": "tool", "tool_call_id": key, "content": json.dumps({"value": value})},
                    ],
                    tools=tools,
                    limit=768,
                    stop=stop,
                )
                if value not in answer.get("text", ""):
                    raise LocalError(
                        "The model did not complete the tool exchange. Check the chat template or use Chat only."
                    )
                return {"model": model, "tool_probe": True, "server": target.label}
        except (TypeError, KeyError, ValueError, RecursionError):
            pass
    raise LocalError("The model did not produce the expected tool call. Check model and parser support.")
