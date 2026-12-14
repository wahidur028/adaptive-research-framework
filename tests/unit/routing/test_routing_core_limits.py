"""Worker reservations and resource reconciliation, without live inference."""

from __future__ import annotations

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from arf_kernel.routing.limits import Limits, Ticket, normalize
from arf_kernel.routing.models import LEAD, Hold, Target
from arf_kernel.routing.policy import Grant

MODEL = Grant(Target("ollama", "extractor"), "private account", "weight-version", True)
OTHER = Grant(Target("vllm", "critic"), "other account", "other-version", True)
TEAM = "research-team"


class ResourceTests(unittest.TestCase):
    def setUp(self) -> None:
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "study" / "budgets.db"
        self.limits = Limits(self.path)

    def test_invalid_rules_or_unusable_models_do_not_reserve(self) -> None:
        for invalid in [False, True, "7", 0, -1, 0.1, None, 2**63]:
            with self.subTest(invalid=invalid), self.assertRaises(Hold):
                self.limits.begin(TEAM, MODEL, {"study_attempts": invalid})
        with self.assertRaises(Hold):
            normalize({"unknown": 10})
        with self.assertRaises(Hold):
            self.limits.begin(TEAM, replace(MODEL, tools=False), {})
        with self.assertRaises(Hold):
            self.limits.begin("role supplied in text", MODEL, {})
        self.assertEqual(self.limits.summary()["attempts"], 0)
        self.assertEqual(self.limits.remaining(TEAM, MODEL, {}), 2**63 - 1)

    def test_usage_and_coverage(self) -> None:
        ticket = self.limits.begin(TEAM, MODEL, {})
        self.limits.tool(ticket)
        self.limits.finish(ticket, ok=True, input_tokens=125, output_tokens=22)
        self.limits.finish(self.limits.begin(LEAD, OTHER, {}), ok=False)
        totals = Limits(self.path).summary()
        self.assertEqual(totals["attempts"], 2)
        self.assertEqual(totals["usage_reports"], 1)
        self.assertEqual(totals["input_tokens"], 125)
        self.assertEqual(totals["output_tokens"], 22)
        self.assertEqual(totals["by_model"]["ollama/extractor"]["successful"], 1)
        self.assertEqual(totals["by_role"][TEAM]["tool_calls"], 1)
        self.assertEqual(totals["by_role"][LEAD]["failed"], 1)
        self.assertNotIn(MODEL.binding.encode(), self.path.read_bytes())
        self.assertNotIn(MODEL.identity.encode(), self.path.read_bytes())
        self.assertNotIn("usage", str(ticket))
        self.assertEqual(totals["pending"], [])

    def test_rejects_usage_estimates_and_repeated_finish(self) -> None:
        ticket = self.limits.begin(TEAM, MODEL, {})
        with self.assertRaises(Hold):
            self.limits.finish(ticket, ok=True, input_tokens=-1)
        with self.assertRaises(Hold):
            self.limits.finish(ticket, ok=True, input_tokens=True)
        self.limits.finish(ticket, ok=True, input_tokens=0, output_tokens=0)
        self.assertEqual(self.limits.summary()["usage_reports"], 1)
        with self.assertRaises(Hold):
            self.limits.finish(ticket, ok=True, input_tokens=42)
        with self.assertRaises(Hold):
            self.limits.check(ticket)

    def test_reservation_cannot_be_reused_after_recovery(self) -> None:
        policy = {"study_attempts": 1, "tool_calls": 4}
        ticket = self.limits.begin(TEAM, MODEL, policy)
        self.limits.tool(ticket)
        resumed = Limits(self.path)
        pending = resumed.summary()["pending"]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["id"], ticket.id)
        self.assertEqual(pending[0]["tool_calls"], 1)
        self.assertEqual(resumed.remaining(LEAD, OTHER, policy), 0)
        with self.assertRaises(Hold):
            resumed.check(Ticket(ticket.id))
        with self.assertRaises(Hold):
            resumed.reconcile(ticket.id, confirmed_stopped=False)
        resumed.reconcile(ticket.id, confirmed_stopped=True)
        with self.assertRaises(Hold):
            self.limits.tool(ticket)
        with self.assertRaises(Hold):
            resumed.reconcile(ticket.id, confirmed_stopped=True)
        with self.assertRaises(Hold):
            resumed.begin(TEAM, MODEL, policy)
        self.assertEqual(resumed.summary()["interrupted"], 1)
        self.assertEqual(resumed.summary()["tool_calls"], 1)
        self.assertEqual(resumed.remaining(TEAM, MODEL, {"study_attempts": 2}), 1)

    def test_role_model_and_study_scope_without_resets(self) -> None:
        policy = {"role_attempts": 2, "study_attempts": 5, "model_attempts": 1}
        first = self.limits.begin(TEAM, MODEL, policy)
        self.limits.finish(first, ok=False)
        renamed = replace(MODEL, target=Target("vllm", "other-name"))
        alias = replace(OTHER, target=Target("vllm", "Extractor:latest"))
        for grant in (MODEL, renamed, alias):
            with self.subTest(model=grant.target.model), self.assertRaises(Hold):
                self.limits.begin(LEAD, grant, policy)
        self.assertEqual(self.limits.remaining(TEAM, OTHER, policy), 1)
        self.limits.finish(self.limits.begin(TEAM, OTHER, policy), ok=True)
        self.assertEqual(self.limits.remaining(TEAM, MODEL, {"role_attempts": 2}), 0)
        self.assertEqual(self.limits.remaining(LEAD, MODEL, {"study_attempts": 5}), 3)
        independent = Limits(self.path.parent / "unrelated.db")
        self.assertEqual(independent.remaining(TEAM, MODEL, policy), 1)
        with self.assertRaises(Hold):
            independent.check(first)

    def test_budget_snapshot_cannot_be_grown_during_worker(self) -> None:
        rules = {"tool_calls": 1}
        ticket = self.limits.begin(TEAM, MODEL, rules)
        rules["tool_calls"] = 10
        self.limits.tool(ticket)
        with self.assertRaises(Hold):
            Limits(self.path).tool(ticket)
        self.limits.check(ticket)
        self.limits.finish(ticket, ok=True)
        self.assertEqual(self.limits.remaining(TEAM, MODEL, {"tool_calls": 1}), 0)

    def test_frozen_attempt_deadline_and_late_answer(self) -> None:
        with (
            patch("arf_kernel.routing.limits.time.time_ns", return_value=10**12) as wall,
            patch("arf_kernel.routing.limits.time.monotonic_ns", return_value=10**11) as mono,
        ):
            t = self.limits.begin(TEAM, MODEL, {"wall_seconds": 2})
            mono.return_value += 1_999_999_999
            self.limits.check(t)
            # Monotonic time still detects expiry when wall clock moves back.
            wall.return_value -= 50_000_000_000
            mono.return_value += 1
            with self.assertRaises(Hold):
                self.limits.check(t)
            with self.assertRaises(Hold):
                self.limits.tool(t)
            with self.assertRaises(Hold):
                self.limits.finish(t, ok=True)
            totals = self.limits.summary()
            self.assertEqual(totals["failed"], 1)
            self.assertEqual(totals["elapsed_ns"], 2_000_000_000)
            self.assertEqual(totals["active"], 0)

    def test_overlapping_time_charges_and_role_limits(self) -> None:
        rules = {"role_wall_seconds": 3, "study_wall_seconds": 5}
        with (
            patch("arf_kernel.routing.limits.time.time_ns", return_value=0) as wall,
            patch("arf_kernel.routing.limits.time.monotonic_ns", return_value=0),
        ):
            first = self.limits.begin(TEAM, MODEL, rules)
            wall.return_value = 1_000_000_000
            second = self.limits.begin(LEAD, OTHER, rules)
            wall.return_value = 2_000_000_000
            self.limits.finish(second, ok=True)
            wall.return_value = 3_000_000_000
            self.limits.finish(first, ok=False)
            self.assertEqual(self.limits.remaining(TEAM, MODEL, rules), 0)
            third = self.limits.begin(LEAD, OTHER, rules)
            wall.return_value = 4_000_000_000
            with self.assertRaises(Hold):
                self.limits.check(third)
            self.assertEqual(self.limits.summary()["elapsed_ns"], 5_000_000_000)
            self.assertEqual(self.limits.remaining("writing-team", OTHER, rules), 0)

    def test_parallel_consumers_never_overbook(self) -> None:
        policy = {"study_attempts": 5, "role_attempts": 3, "tool_calls": 6, "role_tool_calls": 4}

        def reserve(i: int) -> Ticket | None:
            try:
                return Limits(self.path).begin(TEAM if i % 2 else LEAD, MODEL, policy)
            except Hold:
                return None

        def charge(t: Ticket) -> bool:
            try:
                Limits(self.path).tool(t)
                return True
            except Hold:
                return False

        with ThreadPoolExecutor(8) as pool:
            accepted = [t for t in pool.map(reserve, range(25)) if t is not None]
            self.assertEqual(len(accepted), 5)
            self.assertEqual(sum(pool.map(charge, accepted * 6)), 6)
        totals = self.limits.summary()
        self.assertEqual(totals["active"], 5)
        self.assertEqual(totals["tool_calls"], 6)
        for role in (TEAM, LEAD):
            self.assertLessEqual(totals["by_role"][role]["attempts"], 3)
            self.assertLessEqual(totals["by_role"][role]["tool_calls"], 4)

    def test_missing_record_or_wrong_identity_never_refunds(self) -> None:
        for case in ("missing", "empty", "wrong-marker", "gone-marker", "corrupt"):
            ledger = Limits(self.path.parent / (case + ".db"))
            ledger.begin(TEAM, MODEL, {"study_attempts": 1})
            if case == "missing":
                ledger.path.unlink()
            if case == "empty":
                ledger.path.write_bytes(b"")
            if case == "wrong-marker":
                ledger.marker.write_text("f" * 64)
            if case == "gone-marker":
                ledger.marker.unlink()
            if case == "corrupt":
                ledger.path.write_bytes(b"broken")
            with self.subTest(case=case), self.assertRaises(Hold):
                Limits(ledger.path).begin(TEAM, MODEL, {"study_attempts": 1})
