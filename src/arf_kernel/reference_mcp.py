"""The optional FastTrack lookups over MCP Streamable HTTP."""

from __future__ import annotations

import json
from typing import Any, BinaryIO
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__

ENDPOINT = "https://literature.researchfasttrack.com/mcp"
PROTOCOL = "2025-06-18"
TIMEOUT = 8
LIMIT = 1024 * 1024
TOOLS = {"verify_reference": "citation", "get_paper": "id", "search_papers": "query"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def _json(raw: bytes) -> dict[str, Any]:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("FastTrack returned an unreadable record.")
    return data


def _event(stream: BinaryIO, identifier: int) -> dict[str, Any]:
    used, data = 0, []
    while used <= LIMIT:
        line = stream.readline(LIMIT - used + 1)
        used += len(line)
        if not line or used > LIMIT:
            break
        if line.startswith(b"data:"):
            data.append(line[5:].strip(b" \r\n"))
        elif not line.strip() and data:
            message = _json(b"\n".join(data))
            if message.get("id") == identifier:
                return message
            data = []
    raise ValueError("FastTrack did not return an audit response within its size limit.")


class FastTrack:
    """Use only the three research tools and fixed request fields ARF understands."""

    def __init__(self) -> None:
        self.opener = build_opener(NoRedirect())
        self.headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        self.counter = 0
        result = self._rpc(
            "initialize",
            {
                "protocolVersion": PROTOCOL,
                "capabilities": {},
                "clientInfo": {"name": "Adaptive Research Framework", "version": __version__},
            },
        )
        if result.get("protocolVersion") != PROTOCOL:
            raise ValueError("FastTrack uses an MCP protocol version this release does not support.")
        self.headers["MCP-Protocol-Version"] = PROTOCOL
        self._rpc("notifications/initialized", notification=True)
        server = result.get("serverInfo")
        version = server.get("version") if isinstance(server, dict) else ""
        self.version = version[:60] if isinstance(version, str) else ""

    def _rpc(
        self, method: str, params: dict[str, Any] | None = None, *, notification: bool = False
    ) -> dict[str, Any]:
        self.counter += 1
        message: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if not notification:
            message["id"] = self.counter
        request = Request(ENDPOINT, data=json.dumps(message).encode("utf-8"), headers=self.headers)
        with self.opener.open(request, timeout=TIMEOUT) as response:
            if session := response.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = session
            if notification:
                return {}
            if response.headers.get_content_type() == "text/event-stream":
                reply = _event(response, self.counter)
            else:
                raw = response.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise ValueError("The FastTrack response exceeded its size limit.")
                reply = _json(raw)
        result = reply.get("result")
        if reply.get("id") != self.counter or "error" in reply or not isinstance(result, dict):
            raise ValueError("FastTrack could not complete this lookup.")
        return result

    def call(self, name: str, value: str) -> dict[str, Any]:
        arguments: dict[str, str | int] = {TOOLS[name]: value}
        if name == "search_papers":
            arguments["limit"] = 4
        result = self._rpc("tools/call", {"name": name, "arguments": arguments})
        if result.get("isError"):
            raise ValueError("FastTrack reported a lookup error.")
        if isinstance(structured := result.get("structuredContent"), dict):
            return structured
        for block in result.get("content", []):
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                return _json(block["text"].encode("utf-8"))
        raise ValueError("FastTrack returned no usable lookup data.")

    def close(self) -> None:
        if "Mcp-Session-Id" in self.headers:
            with self.opener.open(Request(ENDPOINT, headers=self.headers, method="DELETE"), timeout=TIMEOUT):
                pass
