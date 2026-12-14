"""Run actual loopback HTTP requests to a disposable model fixture."""

from __future__ import annotations

import json
import os
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from unittest.mock import patch

from arf_kernel.routing.local import LocalWorker, LocalWorkerError
from arf_kernel.routing.models import Hold, Outcome, Target, WorkRequest

Json = dict[str, Any]
MODEL = "example:7b"
SECRET = "fixture-only-private-key"
COMMAND: Json = {
    "name": "arf_command",
    "description": "Use the ARF command broker.",
    "inputSchema": {
        "type": "object",
        "properties": {"args": {"type": "array", "items": {"type": "string"}}},
        "required": ["args"],
        "additionalProperties": False,
    },
}


def tool(token: str = "call-1", name: str = "arf_command", args: Any = '{"args":["status"]}') -> Json:
    return {"type": "function", "id": token, "function": {"name": name, "arguments": args}}


def message(*tools: Json) -> Json:
    content = None if tools else "Review pending."
    return {
        "model": MODEL,
        "choices": [
            {
                "finish_reason": "tool_calls" if tools else "stop",
                "message": {"role": "assistant", "content": content, "tool_calls": tools},
            }
        ],
    }


class LocalAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[tuple[str, Json]] = []
        self.sent: list[tuple[str, str | None, Json]] = []
        self.answers: list[tuple[int, Any]] = []
        self.cancelled = False

        def call(name: str, args: Json) -> tuple[bool, str]:
            self.calls.append((name, args))
            return True, "3 tasks remain."

        def check() -> None:
            if self.cancelled:
                raise Hold("Stopped by researcher")

        self.work = WorkRequest(
            target=Target("ollama", MODEL),
            role="research-team",
            instructions="You are a researcher.",
            prompt="Check T1",
            tools=(COMMAND,),
            call=call,
            check=check,
        )
        sent, answers = self.sent, self.answers

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def do_POST(self) -> None:
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sent.append((self.path, self.headers.get("Authorization"), data))
                status, value = answers.pop(0) if answers else (503, {})
                payload = value if isinstance(value, bytes) else json.dumps(value).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                if status == 307:
                    self.send_header("Location", "/unexpected")
                self.end_headers()
                self.wfile.write(payload)

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = server.server_port
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2.0)
        self.addCleanup(server.shutdown)
        self.worker = LocalWorker(self.port, timeout=3)

    def test_exact_model_and_role_bound_tool_loop(self) -> None:
        for host in ("ollama", "vllm"):
            with self.subTest(host=host), patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:1"}):
                self.answers.extend([(200, message(tool())), (200, message())])
                key = SECRET if host == "vllm" else ""
                outcome = LocalWorker(self.port, key)(replace(self.work, target=Target(host, MODEL)))
                self.assertEqual(outcome, Outcome("Review pending.", MODEL, host))
                path, auth, packet = self.sent[-1]
                self.assertEqual(path, "/v1/chat/completions")
                self.assertEqual(auth, "Bearer " + SECRET if key else None)
                self.assertNotIn(SECRET, str(packet))
                self.assertEqual(packet["model"], MODEL)
                self.assertFalse(packet["stream"])
                self.assertEqual(packet["tools"][0]["function"]["parameters"], COMMAND["inputSchema"])
                self.assertEqual(packet["messages"][0]["content"], self.work.instructions)
                self.assertEqual(packet["messages"][1]["content"], self.work.prompt)
                self.assertEqual(packet["messages"][-1]["tool_call_id"], "call-1")
                self.assertEqual(
                    json.loads(packet["messages"][-1]["content"]), {"ok": True, "text": "3 tasks remain."}
                )
        self.assertEqual(self.calls, [("arf_command", {"args": ["status"]})] * 2)

    def test_wrong_or_missing_model_blocks_before_any_tool(self) -> None:
        for model in (None, "", "other-model"):
            packet = message(tool())
            packet["model"] = model
            self.answers.append((200, packet))
            with self.assertRaisesRegex(LocalWorkerError, "requested model"):
                self.worker(self.work)
        self.assertFalse(self.calls)

    def test_malformed_batch_cannot_partially_dispatch(self) -> None:
        for bad in (
            tool("call-2", "arf_assign_team"),
            tool("call-2", "arf_write_file"),
            tool("call-2", args='{"args":["status"],"args":["other"]}'),
            tool("call-2", args={"args": ["status"], "extra": 1}),
            tool("call-2", args={"args": [2]}),
            tool("call-2", args={"args": "status"}),
            tool("call-2", args={}),
            tool(""),
            tool("call-1"),
        ):
            self.answers.append((200, message(tool(), bad)))
            with self.assertRaises(LocalWorkerError):
                self.worker(self.work)
        self.assertFalse(self.calls)

    def test_declared_lead_delegation_is_dispatched_only_through_the_broker(self) -> None:
        schema = {
            "name": "arf_assign_team",
            "description": "Use the registered team broker.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "role": {"type": "string", "enum": ["coding-team", "research-team"]},
                    "task": {"type": "string"},
                },
                "required": ["role", "task"],
            },
        }
        lead = replace(self.work, role="research-lead", tools=(COMMAND, schema))
        args = {"role": "research-team", "task": "Work T3"}
        self.answers.extend([(200, message(tool("c1", "arf_assign_team", args))), (200, message())])
        self.worker(lead)
        self.assertEqual(self.calls, [("arf_assign_team", args)])
        self.answers.append((200, message(tool("c2", "arf_assign_team", {**args, "role": "invented"}))))
        with self.assertRaises(LocalWorkerError):
            self.worker(lead)
        self.assertEqual(len(self.calls), 1)

    def test_replayed_call_is_not_run_twice(self) -> None:
        self.answers.extend([(200, message(tool())), (200, message(tool()))])
        with self.assertRaisesRegex(LocalWorkerError, "repeated"):
            self.worker(self.work)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.sent), 2)

    def test_budget_stops_before_last_unconfirmable_command(self) -> None:
        self.answers.append((200, message(tool())))
        with self.assertRaisesRegex(LocalWorkerError, "budget"):
            LocalWorker(self.port, max_steps=1)(self.work)
        self.assertFalse(self.calls)

    def test_stop_between_two_calls_is_respected(self) -> None:
        def stop(name: str, args: Json) -> tuple[bool, str]:
            self.cancelled = True
            return self.work.call(name, args)

        self.answers.append((200, message(tool(), tool("call-2"))))
        with self.assertRaisesRegex(Hold, "Stopped by researcher"):
            self.worker(replace(self.work, call=stop))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.sent), 1)

    def test_errors_do_not_echo_secrets_or_follow_redirects(self) -> None:
        worker = LocalWorker(self.port, SECRET)
        self.assertNotIn(SECRET, repr(worker))
        for status in (307, 400, 401, 500, 200):
            self.answers.append((status, SECRET.encode()))
            with self.assertRaises(LocalWorkerError) as failure:
                worker(self.work)
            self.assertNotIn(SECRET, str(failure.exception))
        self.assertEqual(len(self.sent), 5)
        self.assertFalse(self.calls)

    def test_aborted_generation_and_oversize_response_cannot_run_tools(self) -> None:
        reply = message(tool())
        reply["choices"][0]["finish_reason"] = "length"
        self.answers.append((200, reply))
        with self.assertRaises(LocalWorkerError):
            self.worker(self.work)
        self.answers.append((200, message(tool())))
        with patch("arf_kernel.routing.local.MAX_RESPONSE", 1), self.assertRaises(LocalWorkerError):
            self.worker(self.work)
        self.assertFalse(self.calls)

    def test_broker_exception_stops_the_loop_without_echoing_secrets(self) -> None:
        def stopped(_name: str, _args: Json) -> tuple[bool, str]:
            raise RuntimeError(SECRET)

        self.answers.append((200, message(tool())))
        with self.assertRaises(LocalWorkerError) as failure:
            self.worker(replace(self.work, call=stopped))
        self.assertEqual(len(self.sent), 1)
        self.assertNotIn(SECRET, str(failure.exception))

    def test_ineligible_endpoint_and_tool_set_refused_before_http(self) -> None:
        for port in (0, 65536, -1, True):
            with self.assertRaises(ValueError):
                LocalWorker(port)
        with self.assertRaises(ValueError):
            LocalWorker(self.port, "token\r\n")
        with self.assertRaises(Hold):
            self.worker(replace(self.work, target=Target("codex", "example")))
        with self.assertRaises(Hold):
            self.worker(replace(self.work, tools=({**COMMAND, "name": "arf_assign_team"},)))
        self.assertFalse(self.sent)
