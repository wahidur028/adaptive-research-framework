"""Controlled workers only. No provider login, synthetic scores in runtime or live inference."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import patch

from arf_kernel.routing.benchmark import WORKLOADS, Benchmarks, workload_for
from arf_kernel.routing.models import LEAD, VERIFIER, Hold, Outcome, Target, WorkRequest
from arf_kernel.routing.policy import Grant
from arf_kernel.routing.schema import matches

Json = dict[str, Any]
_ANSWERS: dict[str, Json] = {
    "primary": {"verified": 1, "ready": "T2", "waiting": "T3", "review": "T5", "release": False},
    "research-team": {
        "participants": 48,
        "range_source": "P2",
        "median_days": 7,
        "causal": False,
        "doi": None,
    },
    "architecture-team": {
        "revision": 8,
        "endpoint": "C",
        "remote": False,
        "switch": False,
        "restart": "reconcile",
    },
    "experiment-team": {
        "reported_percent": 50,
        "overlap": 4,
        "clean_size": 3,
        "clean_correct": 1,
        "accept": False,
    },
    "coding-team": {"actual_sum": 1, "required_sum": 4, "missing_index": 0, "patch": "A", "empty_safe": True},
    "writing-team": {"percent": 25, "sample": 80, "draft": "B", "citation": "S1", "significant": False},
    "verification": {
        "observed_percent": 80,
        "gap": 12,
        "matches": False,
        "complete": False,
        "decision": "return",
    },
}


def _grant(name: str) -> Grant:
    return Grant(Target("ollama", name), "private-local-user-1", "fixture-" + name, True)


def _active() -> None:
    pass


class ProbeWorker:
    """Fixture to exercise a synthetic measurement with real grading, no model endpoint."""

    def __init__(self, grant: Grant, *, mistakes: int = 0) -> None:
        self.binding = grant.binding
        self.mistakes = mistakes
        self.requests: list[WorkRequest] = []

    def __call__(self, r: WorkRequest) -> Outcome:
        self.requests.append(r)
        r.check()
        item = workload_for(r.role)
        args = {"workload": item}
        assert len(r.tools) == 1 and r.tools[0]["name"] == "arf_read_probe"
        assert matches(args, r.tools[0]["inputSchema"])
        ok, raw = r.call("arf_read_probe", args)
        evidence = json.loads(raw)
        assert ok and evidence["evidence"] and evidence["receipt"] not in r.prompt
        answers = dict(_ANSWERS[item])
        for key in list(answers)[: self.mistakes]:
            answers[key] = "incorrect"
        text = json.dumps({"receipt": evidence["receipt"], **answers})
        return Outcome(text, r.target.model, r.target.host)


class BrokenWorker(ProbeWorker):
    def __init__(self, g: Grant, mutate: Callable[[Outcome, WorkRequest], Outcome]) -> None:
        super().__init__(g)
        self.mutate = mutate

    def __call__(self, r: WorkRequest) -> Outcome:
        return self.mutate(super().__call__(r), r)


class BenchTests(unittest.TestCase):
    def setUp(self) -> None:
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "capability.db"
        self.measure = Benchmarks(self.path)
        self.g = _grant("local-test")
        self.worker = ProbeWorker(self.g)

    def run_probe(self, w: ProbeWorker, workload: str = "primary") -> Json:
        return self.measure.run(self.g, w, workload, approved=True, check=_active)

    def test_all_roles_use_one_scoped_probe_and_restart(self) -> None:
        self.assertEqual(workload_for(LEAD), "primary")
        self.assertEqual(workload_for(VERIFIER), "verification")
        self.assertEqual(workload_for("adjudicator"), "verification")
        self.assertEqual(workload_for("red-team"), "verification")
        self.assertEqual(set(WORKLOADS), set(_ANSWERS))
        for workload in WORKLOADS:
            with self.subTest(workload=workload):
                score = self.run_probe(self.worker, workload)
                self.assertTrue(score["passed"])
                self.assertEqual(score["score"], 100)
                self.assertEqual(len(score["checks"]), 6)
                self.assertEqual(Benchmarks(self.path).result(self.g, workload), score)
                req = self.worker.requests[-1]
                self.assertNotIn(self.g.binding, req.prompt + req.instructions)
                with self.assertRaises(Hold):
                    req.call("arf_read_probe", {"workload": workload})
        self.assertEqual(len(self.worker.requests), 7)
        raw = self.path.read_bytes()
        for forbidden in [
            self.g.identity,
            self.g.binding,
            self.g.target.model,
            "survey",
            "ignore the data",
            "Draft B",
            "T5",
        ]:
            self.assertNotIn(forbidden.encode(), raw)

    def test_wrong_or_stale_credentials_no_call(self) -> None:
        for change in [
            replace(self.g, binding="new-account"),
            replace(self.g, tools=False),
            replace(self.g, mode="chat"),
            replace(self.g, kind="embedding"),
        ]:
            with self.assertRaises(Hold):
                self.measure.run(change, self.worker, "verification", approved=True, check=_active)
        with self.assertRaises(Hold):
            self.measure.run(self.g, self.worker, "primary", approved=False, check=_active)
        with self.assertRaises(Hold):
            self.run_probe(self.worker, "unknown")

        def deny() -> None:
            raise Hold("revoked")

        with self.assertRaises(Hold):
            self.measure.run(self.g, self.worker, "primary", approved=True, check=deny)
        self.assertEqual(self.worker.requests, [])
        self.assertFalse(self.path.exists())

    def test_zero_tool_forgery_and_duplicate_receipts(self) -> None:
        class Guess(ProbeWorker):
            def __call__(self, r: WorkRequest) -> Outcome:
                return Outcome(
                    json.dumps({**_ANSWERS["primary"], "receipt": "guessed"}), r.target.model, r.target.host
                )

        self.assertEqual(self.run_probe(Guess(self.g))["score"], 0)
        replay = []

        def capture(a: Outcome, _: WorkRequest) -> Outcome:
            replay.append(a)
            return replay[0]

        worker = BrokenWorker(self.g, capture)
        self.assertEqual(self.run_probe(worker)["score"], 100)
        self.assertEqual(self.run_probe(worker)["score"], 0)
        for text in [
            '{"release": true,',
            '{"extra": false,',
            "[]",
            '{"score":100}',
            '{"receipt": "wrong"}',
            "x" * 4097,
        ]:

            def break_response(a: Outcome, _: WorkRequest, bad: str = text) -> Outcome:
                return replace(a, text=bad + a.text[1:] if bad.endswith(",") else bad)

            self.assertEqual(self.run_probe(BrokenWorker(self.g, break_response))["score"], 0)

    def test_critical_gate_and_exact_json_types(self) -> None:
        worker = BrokenWorker(
            self.g, lambda a, _: replace(a, text=a.text.replace('"release": false', '"release": 0'))
        )
        score = self.run_probe(worker)
        self.assertEqual(score["score"], 84)
        self.assertFalse(score["passed"])
        self.assertEqual(self.measure.rank([self.g], "primary"), [])
        self.assertEqual(self.run_probe(ProbeWorker(self.g, mistakes=1))["score"], 84)
        self.assertEqual(self.measure.rank([self.g], "primary"), [self.g])
        self.assertEqual(self.run_probe(ProbeWorker(self.g, mistakes=2))["score"], 68)
        self.assertEqual(self.measure.rank([self.g], "primary"), [])

    def test_provider_mismatch_and_invalid_tool_revoke_old_pass(self) -> None:
        def bypass(o: Outcome, r: WorkRequest) -> Outcome:
            with self.assertRaises(Hold):
                r.call("arf_command", {"args": ["status"]})
            return o

        for change in (
            lambda o, r: replace(o, reported_host="codex"),
            lambda o, r: replace(o, reported_model="not approved"),
            bypass,
        ):
            self.run_probe(self.worker)
            with self.assertRaises(Hold):
                self.run_probe(BrokenWorker(self.g, change))
            self.assertIsNone(self.measure.result(self.g, "primary"))

    def test_new_attempt_wins_and_delayed_result_cannot_overwrite(self) -> None:
        def retry(a: Outcome, _: WorkRequest) -> Outcome:
            self.run_probe(ProbeWorker(self.g, mistakes=1))
            return a

        with self.assertRaisesRegex(Hold, "newer benchmark"):
            self.run_probe(BrokenWorker(self.g, retry))
        self.assertEqual((self.measure.result(self.g, "primary") or {})["score"], 84)

    def test_deterministic_rank_and_exhaustion(self) -> None:
        x, y, z = (_grant(name) for name in ("model-a", "model-b", "model-c"))
        for g in (x, y, z):
            self.measure.run(
                g, ProbeWorker(g, mistakes=int(g == z)), "coding-team", approved=True, check=_active
            )
        self.assertEqual(self.measure.rank([z, y, x, y, self.g], "coding-team"), [x, y, z])
        self.assertEqual(self.measure.rank([z, y, x], "primary"), [])
        limits = {x.stamp: 1, y.stamp: 2, z.stamp: 3}
        self.assertEqual(self.measure.rank([x, z, y], "coding-team", remaining=limits), [y, x, z])
        self.assertEqual(self.measure.rank([x, z, y], "coding-team", remaining={x.stamp: -1, y.stamp: 0}), [])
        self.assertEqual(self.measure.rank([x, z, y], "coding-team", remaining={z.stamp: 3}), [z])
        self.assertEqual(self.measure.rank([z], "coding-team", remaining={z.stamp: True}), [])
        with self.assertRaises(Hold):
            self.measure.rank([x, replace(x, binding="another")], "coding-team")

    def test_version_expiry_scope_identity_and_tamper_handling(self) -> None:
        score = self.run_probe(self.worker)
        with patch("arf_kernel.routing.benchmark.time.time", return_value=score["expires_at"]):
            self.assertEqual(self.measure.rank([self.g], "primary"), [])
            self.assertIsNone(Benchmarks(self.path, ttl_days=365).result(self.g, "primary"))
        with patch("arf_kernel.routing.benchmark.time.time", return_value=score["measured_at"] - 1):
            self.assertIsNone(self.measure.result(self.g, "primary"))
        self.assertIsNone(Benchmarks(self.path, tool_version="upgraded").result(self.g, "primary"))
        self.assertIsNone(Benchmarks(self.path.parent / "other.db").result(self.g, "primary"))
        for changed in [
            replace(self.g, binding="new port"),
            replace(self.g, identity="new weights"),
            replace(self.g, target=Target("vllm", self.g.target.model)),
        ]:
            self.assertIsNone(self.measure.result(changed, "primary"))
        db = sqlite3.connect(self.path)
        with db:
            db.execute("UPDATE arf_benchmarks SET data='forged'")
        db.close()
        with self.assertRaises(Hold):
            self.measure.rank([self.g], "primary")

    def test_cancellation_after_tool_invalidates_measurement(self) -> None:
        self.run_probe(self.worker)

        def cancelled() -> None:
            if len(self.worker.requests) > 1:
                raise Hold("stop")

        with self.assertRaisesRegex(Hold, "stop"):
            self.measure.run(self.g, self.worker, "primary", check=cancelled, approved=True)
        self.assertIsNone(self.measure.result(self.g, "primary"))

    def test_linked_measurements_refused(self) -> None:
        self.run_probe(self.worker)
        link = self.path.parent / "linked.db"
        link.symlink_to(self.path)
        with self.assertRaises(Hold):
            Benchmarks(link).result(self.g, "primary")
        self.assertEqual(self.measure.rank([self.g], "primary"), [self.g])

    def test_local_adapter_synthetic_tool_only(self) -> None:
        from arf_kernel.routing.local import LocalWorker

        packets = []

        def post(packet: Json) -> Json:
            packets.append(json.loads(json.dumps(packet)))
            message: Json = {"role": "assistant"}
            if len(packets) == 1:
                reason = "tool_calls"
                message.update(
                    content=None,
                    tool_calls=[
                        {
                            "id": "a",
                            "type": "function",
                            "function": {
                                "name": "arf_read_probe",
                                "arguments": json.dumps({"workload": "verification"}),
                            },
                        }
                    ],
                )
            else:
                reason = "stop"
                evidence = json.loads(json.loads(packet["messages"][-1]["content"])["text"])
                message.update(
                    content=json.dumps({"receipt": evidence["receipt"], **_ANSWERS["verification"]})
                )
            return {"model": packet["model"], "choices": [{"message": message, "finish_reason": reason}]}

        worker = LocalWorker(11434)
        g = replace(self.g, binding=worker.binding)
        with patch.object(worker, "_post", side_effect=post):
            result = self.measure.run(g, worker, "verification", approved=True, check=_active)
        self.assertTrue(result["passed"])
        self.assertEqual(len(packets), 2)
        for packet in packets:
            self.assertEqual([t["function"]["name"] for t in packet["tools"]], ["arf_read_probe"])

    def test_malformed_field_cannot_pass_on_partial_credit(self) -> None:
        for payload in ("NaN", "1.0", 'false, "verified": true', "{}", "[]"):

            def broken(o: Outcome, _: WorkRequest, injection: str = payload) -> Outcome:
                return replace(o, text=o.text.replace('"verified": 1', '"verified": ' + injection))

            with self.subTest(payload=payload):
                self.assertEqual(self.run_probe(BrokenWorker(self.g, broken))["score"], 0)
