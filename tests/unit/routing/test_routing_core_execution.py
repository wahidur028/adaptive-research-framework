"""Managed dispatch across isolated workers, with a simulated study and model endpoints."""

from __future__ import annotations

import json
import re
import threading
import unittest
from collections.abc import Callable
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from test_routing_core_local import COMMAND, message, tool
from test_routing_core_policy import ADJ, CAT, HYB, REVIEW, ROLES, TEAM, A, C, P, S, V, configure

from arf_kernel.routing.execution import Engine, bind, run_turn
from arf_kernel.routing.local import LocalWorker
from arf_kernel.routing.models import LEAD, Hold, Outcome, Worker, WorkRequest
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.state import RoutingStore

Json = dict[str, Any]
DELEGATE = "arf_assign_team"
ASSIGN: Json = {
    "name": DELEGATE,
    "description": "Assign a named role",
    "inputSchema": {
        "type": "object",
        "properties": {"role": {"type": "string"}, "task": {"type": "string"}},
        "required": ["role", "task"],
        "additionalProperties": False,
    },
}


class StudyDouble:
    roles = ROLES

    def __init__(self) -> None:
        self.assignments: list[tuple[str, str]] = []
        self.actions: list[tuple[str, list[str]]] = []
        self.revisions: dict[str, str] = {}
        self.verified: set[str] = set()
        self.stopped = False

    def check(self) -> None:
        if self.stopped:
            raise Hold("Paused")

    def instructions(self, role: str) -> str:
        return f"Act as {role}"

    def tools(self, role: str) -> tuple[Json, ...]:
        return (COMMAND, ASSIGN) if role == LEAD else (COMMAND,)

    def delegate(self, role: str, order: str) -> tuple[str, ...]:
        self.assignments.append((role, order))
        return tuple(re.findall(r"[TW]\d+", order))

    def summary(self, role: str, ids: tuple[str, ...]) -> str:
        return "Open " + ",".join(k for k in ids if k not in self.verified)

    def submission(self, key: str) -> str:
        return self.revisions.get(key, "")

    def call(self, role: str, name: str, params: Json) -> tuple[bool, str]:
        args = params["args"]
        self.actions.append((role, args))
        if args[1] in ("submit", "finish"):
            self.revisions[args[2]] = args[2] + "-r1"
        if args[1] == "verify":
            self.verified.add(args[2])
        return True, "Acknowledged"


class SimulatedWorker:
    def __init__(
        self, grant: Grant, step: Callable[[WorkRequest], object], events: list[tuple[str, str]]
    ) -> None:
        self.binding = grant.binding
        self.step = step
        self.events = events

    def __call__(self, request: WorkRequest) -> Outcome:
        self.events.append((request.role, request.target.model))
        self.step(request)
        return Outcome("Everything is done.", request.target.model, request.target.host)


def assign(r: WorkRequest, role: str, order: str) -> str:
    return r.call(DELEGATE, {"role": role, "task": order})[1]


def cmd(r: WorkRequest, *args: str) -> None:
    r.call("arf_command", {"args": list(args)})


class DispatchTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = RoutingStore(Path(temp.name) / "route.db")
        self.study = StudyDouble()
        self.choice = configure(self.store)
        self.inventory = CAT
        self.events: list[tuple[str, str]] = []
        self.workers: dict[str, Worker] = {}
        self.limit = 128

    def worker(self, grant: Grant, step: Callable[[WorkRequest], object]) -> None:
        bind(self.workers, grant, SimulatedWorker(grant, step, self.events))

    def execute(self) -> Outcome:
        engine = Engine(self.store, self.study, lambda: self.inventory, self.workers, max_calls=self.limit)
        return run_turn(
            self.store,
            self.choice,
            single=lambda: self.fail("Do not downgrade."),
            engine=engine,
            prompt="Confidential lead context",
        )

    def test_work_and_independent_verification_with_isolated_context(self) -> None:
        self.choice = configure(self.store, {**HYB, "overrides": {"coding-team": C.target.as_dict()}})

        def lead(r: WorkRequest) -> None:
            self.assertIn("Open T1", assign(r, "coding-team", "Work T1"))
            self.assertNotIn("Open T1", assign(r, REVIEW, "Verify T1"))
            self.assertIn("Open W1", assign(r, TEAM, "Work W1"))
            assign(r, REVIEW, "Verify W1")

        def code(r: WorkRequest) -> None:
            self.assertEqual(self.study.assignments[-1], ("coding-team", "Work T1"))
            self.assertNotIn("Confidential", r.prompt)
            cmd(r, "arf", "--as", "coding-team", "todo", "submit", "T1")

        def review(r: WorkRequest) -> None:
            self.assertNotIn("Everything is done.", r.prompt)
            key = self.study.assignments[-1][1].split()[1]
            cmd(r, "todo", "show", key)
            cmd(r, "todo", "verify", key)

        self.worker(P, lead)
        self.worker(S, lambda r: cmd(r, "task", "finish", "W1"))
        self.worker(C, code)
        self.worker(V, review)
        self.assertEqual(self.execute().reported_model, "primary")
        self.assertEqual(
            self.events,
            [
                (LEAD, "primary"),
                ("coding-team", "coding"),
                (REVIEW, "verifier"),
                (TEAM, "specialist"),
                (REVIEW, "verifier"),
            ],
        )
        self.assertEqual(self.study.verified, {"T1", "W1"})
        self.assertEqual(self.study.actions[0][1], ["todo", "submit", "T1"])
        self.assertNotIn("Confidential", json.dumps(self.store.history()))
        self.assertEqual(len([x for x in self.store.history() if x["event"] == "reported"]), 5)

    def test_author_model_collision_during_adjudication(self) -> None:
        def lead(r: WorkRequest) -> None:
            if not self.study.revisions:
                assign(r, REVIEW, "Work T1")
            assign(r, ADJ, "Verify T1")

        self.worker(P, lead)
        self.worker(V, lambda r: cmd(r, "todo", "submit", "T1"))
        with self.assertRaisesRegex(Hold, "second verifier"):
            self.execute()
        self.assertEqual(self.study.verified, set())
        self.choice = configure(self.store, {**HYB, "second_verifier": A.target.as_dict()})
        self.worker(A, lambda r: cmd(r, "todo", "verify", "T1"))
        self.execute()
        self.assertEqual(self.events[-1], (ADJ, "adjudicator"))
        self.assertEqual(self.study.verified, {"T1"})

    def test_author_cannot_be_forgotten_on_upgrade_or_new_model_selection(self) -> None:
        self.worker(P, lambda r: assign(r, REVIEW, "Verify T2"))
        self.study.revisions["T2"] = "T2-existing"
        with self.assertRaisesRegex(Hold, "Unrecorded producer"):
            self.execute()
        self.assertEqual(self.events, [(LEAD, "primary")])
        with self.store.turn(self.choice) as token:
            self.store.record_author(token, "T2-existing", V)
        with self.assertRaisesRegex(Hold, "second verifier"):
            self.execute()

    def test_reviewer_cannot_mutate_another_task_or_ticket(self) -> None:
        self.worker(P, lambda r: assign(r, REVIEW, "Verify T1"))
        self.study.revisions["T1"] = "rev1"
        with self.store.turn(self.choice) as token:
            self.store.record_author(token, "rev1", S)
            self.store.record_author(token, "rev2", S)

        def review(r: WorkRequest) -> None:
            for args in (
                ["todo", "verify", "T2"],
                ["todo", "submit", "T1"],
                ["review", "submit", "T1"],
                ["--as", "research-lead", "todo", "verify", "T1"],
                ["todo", "read", "T2"],
            ):
                with self.assertRaises(Hold):
                    cmd(r, *args)
            self.study.revisions["T1"] = "rev2"
            cmd(r, "todo", "verify", "T1")

        self.worker(V, review)
        with self.assertRaisesRegex(Hold, "submission changed"):
            self.execute()
        self.assertFalse(self.study.actions)

    def test_unavailable_worker_keeps_the_assigned_task(self) -> None:
        self.worker(P, lambda r: assign(r, TEAM, "Work T1"))
        with self.assertRaisesRegex(Hold, "unavailable"):
            self.execute()
        self.assertEqual(self.study.assignments, [(TEAM, "Work T1")])
        self.assertEqual(self.store.history()[-1]["event"], "hold")
        self.assertFalse(self.study.verified)

    def test_shared_tool_budget_retained_across_delegation(self) -> None:
        self.limit = 1
        self.worker(P, lambda r: assign(r, TEAM, "Work T1"))
        self.worker(S, lambda r: cmd(r, "todo", "start", "T1"))
        with self.assertRaisesRegex(Hold, "shared tool"):
            self.execute()
        self.assertFalse(self.study.actions)

    def test_worker_cannot_delegate_or_change_its_role(self) -> None:
        self.worker(P, lambda r: assign(r, TEAM, "Work T1"))

        def specialist(r: WorkRequest) -> None:
            with self.assertRaises(Hold):
                assign(r, REVIEW, "Verify T1")
            with self.assertRaises(Hold):
                cmd(r, "--as", LEAD, "todo", "assign", "T1")
            with self.assertRaises(Hold):
                cmd(r, "--as", TEAM, "--as", TEAM, "todo", "submit", "T1")
            with self.assertRaises(Hold):
                cmd(r, "todo", "verify", "T1")
            self.study.stopped = True
            cmd(r, "todo", "submit", "T1")

        self.worker(S, specialist)
        with self.assertRaisesRegex(Hold, "Paused"):
            self.execute()
        self.assertFalse(self.study.actions)

    def test_account_revocation_or_binding_mismatch_stops_before_dispatch(self) -> None:
        with self.assertRaises(Hold):
            bind(self.workers, P, SimulatedWorker(C, lambda r: None, self.events))
        self.workers[P.stamp] = SimulatedWorker(C, lambda r: None, self.events)
        with self.assertRaisesRegex(Hold, "binding"):
            self.execute()
        self.assertEqual(self.events, [])
        self.workers.clear()
        self.inventory = Catalog([replace(P, binding="a different account"), S, V])
        self.worker(P, lambda r: None)
        with self.assertRaisesRegex(Hold, "changed"):
            self.execute()
        self.assertFalse(self.events)

    def test_tool_callbacks_cannot_outlive_their_assignment(self) -> None:
        captured: list[WorkRequest] = []
        self.worker(P, lambda r: assign(r, TEAM, "Work T1"))
        self.worker(S, captured.append)
        self.execute()
        with self.assertRaises(Hold):
            cmd(captured[0], "todo", "submit", "T1")
        self.assertFalse(self.study.actions)

    def test_local_http_lead_specialist_and_reviewer(self) -> None:
        sent: list[Json] = []

        def respond(model: str, *calls: Json) -> Json:
            return {**message(*calls), "model": model}

        def order(role: str, text: str) -> Json:
            return tool(text, DELEGATE, {"role": role, "task": text})

        replies = [
            respond("primary", order(TEAM, "Work T1")),
            respond("specialist", tool("submit", args={"args": ["todo", "submit", "T1"]})),
            respond("specialist"),
            respond("primary", order(REVIEW, "Verify T1")),
            respond("verifier", tool("verify", args={"args": ["todo", "verify", "T1"]})),
            respond("verifier"),
            respond("primary"),
        ]

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def do_POST(self) -> None:
                sent.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                payload = json.dumps(replies.pop(0)).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                worker = LocalWorker(server.server_port)
                grants = [replace(g, binding=worker.binding) for g in (P, S, V)]
                self.inventory = Catalog(grants, local_only=True)
                preview = self.store.preview(
                    HYB, expected=1, primary=P.target, catalog=self.inventory, context="pin"
                )
                self.choice = self.store.confirm(
                    preview["nonce"], consent=True, primary=P.target, catalog=self.inventory, context="pin"
                )
                for g in grants:
                    bind(self.workers, g, worker)
                self.execute()
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(
            [item["model"] for item in sent],
            ["primary", "specialist", "specialist", "primary", "verifier", "verifier", "primary"],
        )
        self.assertNotIn("Confidential", json.dumps(sent[1:3] + sent[4:6]))
        self.assertEqual(self.study.verified, {"T1"})
        self.assertFalse(replies)
