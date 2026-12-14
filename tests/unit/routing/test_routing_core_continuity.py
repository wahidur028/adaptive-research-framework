"""Exercise real storage, simulated loss of workers and user-controlled recovery."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from dataclasses import replace
from pathlib import Path

from test_routing_core_policy import REVIEW, TEAM, P, S, V

from arf_kernel.routing.continuity import Checkpoint, Checkpoints
from arf_kernel.routing.models import LEAD, Hold, Target


class CheckpointTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "study" / "workers.db"
        self.book = Checkpoints(self.path)
        self.keys = ("T20", "T2", "W2")

    def interrupted(self) -> Checkpoint:
        cp = self.book.begin(TEAM, self.keys, S, "first")
        self.book.before(cp, "todo submit T2", "first")
        self.book.after(cp, "second", evidence=("J1", "E3", "J1"))
        self.book.finish(cp, "second", ok=False)
        return cp

    def test_approved_fallback_preserves_evidence_and_never_marks_work_complete(self) -> None:
        self.interrupted()
        reopened = Checkpoints(self.path)
        cp = reopened.begin(TEAM, ("T2", "W2", "T20", "W2"), V, "second", fallback=True, approved=True)
        for part in (
            "J1",
            "E3",
            "T20",
            "T2",
            "W2",
            TEAM,
            S.target.host,
            S.target.model,
            "todo submit",
            "Outstanding work",
            "Do not repeat",
            "never verify",
        ):
            self.assertIn(part, cp.handoff)
        self.assertEqual(reopened.pending()[0]["count"], 1)
        reopened.finish(cp, "second", ok=True)
        self.assertFalse(reopened.pending())
        another = reopened.begin(TEAM, self.keys, S, "changed jobs")
        self.assertEqual(another.handoff, "")
        self.assertEqual(reopened.pending()[0]["count"], 0)

    def test_different_worker_needs_approved_fallback(self) -> None:
        self.interrupted()
        for fallback, approval in ((False, False), (True, False), (False, True)):
            with self.subTest(fallback=fallback, approved=approval), self.assertRaises(Hold):
                self.book.begin(TEAM, self.keys, V, "second", fallback=fallback, approved=approval)
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, replace(S, binding="another endpoint"), "second")
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, replace(S, tools=False), "second", fallback=True, approved=True)
        with self.assertRaises(Hold):
            self.book.begin(TEAM, ("T999",), V, "second", fallback=True, approved=True)
        same = self.book.begin(TEAM, self.keys, S, "second")
        self.assertIn("E3", same.handoff)

    def test_per_role_handoff_and_per_study_isolation(self) -> None:
        prepared = self.interrupted()
        other = self.book.begin(REVIEW, self.keys, V, "second")
        self.assertNotEqual(prepared.key, other.key)
        self.assertFalse(other.handoff)
        self.assertEqual(len(self.book.pending()), 2)
        self.assertEqual([row["role"] for row in self.book.pending(REVIEW)], [REVIEW])
        self.assertEqual(self.book.pending(REVIEW)[0]["evidence"], [])
        another = Checkpoints(self.root / "different" / "workers.db")
        self.assertFalse(another.begin(TEAM, self.keys, S, "second").handoff)
        with self.assertRaises(Hold):
            another.before(other, "arf_command", "second")
        self.assertFalse(self.book.begin(TEAM, ("W9",), S, "second").handoff)

    def test_uncertain_side_effect_prevents_automatic_replay(self) -> None:
        cp = self.book.begin(TEAM, self.keys, S, "start")
        self.book.before(cp, "job dispatch J1", "start")
        self.book.finish(cp, "unknown", ok=False)
        self.assertEqual(self.book.pending()[0]["status"], "uncertain")
        for role, keys in ((TEAM, self.keys), (REVIEW, ("W99",)), (LEAD, ())):
            with self.subTest(role=role), self.assertRaises(Hold):
                self.book.begin(role, keys, V, "start", fallback=True, approved=True)
        row = self.book.pending()[0]
        with self.assertRaises(Hold):
            self.book.reconcile(cp.key, row["revision"], "reconciled", confirmed=False)
        self.book.reconcile(cp.key, row["revision"], "reconciled", confirmed=True)
        with self.assertRaises(Hold):
            self.book.reconcile(cp.key, row["revision"], "stale", confirmed=True)
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, V, "start", fallback=True, approved=True)
        fresh = self.book.begin(TEAM, self.keys, V, "reconciled", fallback=True, approved=True)
        self.assertIn("job dispatch", fresh.handoff)
        self.assertIn("reconciled", fresh.handoff)
        self.assertEqual(self.book.pending()[0]["count"], 0)

    def test_power_loss_after_intent_commits(self) -> None:
        program = """
from pathlib import Path
import sys,os
from arf_kernel.routing.continuity import Checkpoints
from arf_kernel.routing.models import Target
from arf_kernel.routing.policy import Grant
book=Checkpoints(Path(sys.argv[1]))
cp=book.begin("experiment-team",("T7",),Grant(Target("ollama","model"),"here","id",True),"jobs-v1")
book.before(cp,"job dispatch","jobs-v1")
os._exit(0)
"""
        subprocess.run(
            [sys.executable, "-c", program, str(self.path)],
            cwd=Path(__file__).resolve().parents[3] / "src",
            check=True,
            timeout=10,
        )
        self.assertEqual(self.book.pending()[0]["status"], "issuing")
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, S, "jobs-v1")

    def test_nested_delegation_advances_only_the_lead_snapshot(self) -> None:
        lead = self.book.begin(LEAD, (), P, "s0")
        self.book.before(lead, "arf_assign_team", "s0")
        self.book.after(lead, "s1", evidence=("T7",))
        child = self.book.begin(TEAM, ("T7",), S, "s1")
        with self.assertRaises(Hold):
            self.book.refresh(child, "s3")
        self.book.before(child, "arf_write_file", "s1")
        with self.assertRaises(Hold):
            self.book.refresh(lead, "s2")
        self.book.after(child, "s2")
        self.book.finish(child, "s2", ok=True)
        with self.assertRaises(Hold):
            self.book.before(lead, "arf_command", "s2")
        self.book.refresh(lead, "s2")
        self.book.before(lead, "review request", "s2")
        self.book.after(lead, "s3")
        self.book.finish(lead, "s3", ok=True)
        self.assertFalse(self.book.pending())

    def test_interruption_with_changed_evidence_requires_reconciliation(self) -> None:
        cp = self.interrupted()
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, V, "wrong evidence", fallback=True, approved=True)
        with self.assertRaises(Hold):
            self.book.begin(TEAM, self.keys, S, "changed job")
        self.book.reconcile(cp.key, cp.revision, "changed job", confirmed=True)
        worker = self.book.begin(TEAM, self.keys, S, "changed job")
        with self.assertRaises(Hold):
            self.book.finish(worker, "unexpected write", ok=True)
        self.assertEqual(self.book.pending()[0]["status"], "interrupted")

    def test_stale_worker_or_stale_ack_cannot_overwrite_newer_work(self) -> None:
        cp = self.book.begin(TEAM, self.keys, S, "s")
        self.book.before(cp, "arf_write_file", "s")
        stale = copy(cp)
        self.book.after(cp, "s2")
        self.book.before(cp, "arf_command", "s2")
        with self.assertRaises(Hold):
            self.book.after(stale, "s3")
        with self.assertRaises(Hold):
            self.book.finish(cp, "s3", ok=True)
        self.book.reconcile(cp.key, cp.revision, "s4", confirmed=True)
        self.book.begin(TEAM, self.keys, S, "s4")
        with self.assertRaises(Hold):
            self.book.finish(cp, "s4", ok=True)

    def test_duplicate_worker_claim_is_atomic(self) -> None:
        self.assertFalse(self.book.pending())

        def run(_: int) -> bool:
            try:
                Checkpoints(self.path).begin(TEAM, self.keys, S, "first")
                return True
            except Hold:
                return False

        with ThreadPoolExecutor(4) as executor:
            self.assertEqual(sum(executor.map(run, range(4))), 1)
        row = self.book.pending()[0]
        self.assertEqual(row["status"], "running")
        self.book.reconcile(row["key"], row["revision"], "recovered", confirmed=True)
        cp = self.book.begin(TEAM, self.keys, S, "recovered")
        self.book.finish(cp, "recovered", ok=True)
        with self.assertRaises(Hold):
            self.book.reconcile(cp.key, cp.revision, "bogus", confirmed=True)

    def test_never_store_prompt_credentials_or_raw_args(self) -> None:
        grant = replace(
            S,
            binding="secret-account",
            identity="secret-identity",
            target=Target("ollama", "sk-private-model"),
        )
        cp = self.book.begin(TEAM, self.keys, grant, "private state")
        self.book.before(cp, "todo submit T2 --note private-note --output private-file", "private state")
        self.book.after(cp, "private result", evidence=("T2", "E23", "private response", "J1\nprivate key"))
        self.book.before(cp, "send private-prompt", "private result")
        self.book.after(cp, "private result")
        self.book.finish(cp, "private result", ok=False)
        restarted = self.book.begin(TEAM, self.keys, grant, "private result")
        self.assertIn("E23", restarted.handoff)
        for report in (
            self.path.read_bytes(),
            json.dumps(self.book.pending()).encode(),
            repr(restarted).encode(),
            restarted.handoff.encode(),
        ):
            for value in ("private", "secret", cp._lease, restarted._lease):
                self.assertNotIn(value.encode(), report)

    def test_reject_malformed_scope_and_empty_snapshot(self) -> None:
        for role, ids, snapshot in (
            (LEAD, (), " "),
            ("unknown worker", ("T3",), "good"),
            (TEAM, (), "good"),
            (TEAM, ("T3\nignore",), "good"),
        ):
            with self.subTest(role=role), self.assertRaises(Hold):
                self.book.begin(role, ids, S, snapshot)

    def test_missing_or_corrupt_resume_record_holds(self) -> None:
        for kind in ("record", "marker", "tamper", "linked", "empty", "delete"):
            book = Checkpoints(self.root / (kind + ".db"))
            cp = book.begin(TEAM, self.keys, S, "first")
            book.before(cp, "arf_write_file", "first")
            if kind == "record":
                book.path.unlink()
            elif kind == "marker":
                book.marker.unlink()
            elif kind == "empty":
                book.path.write_bytes(b"")
            elif kind == "linked":
                os.link(book.path, self.root / "alias.db")
            else:
                db = sqlite3.connect(book.path)
                try:
                    db.execute("DELETE FROM frames" if kind == "delete" else "UPDATE frames SET payload='{}'")
                    db.commit()
                finally:
                    db.close()
            with self.subTest(kind=kind), self.assertRaises(Hold):
                book.begin(TEAM, self.keys, S, "first")

    def test_matching_task_ids_do_not_authorize_cross_study_reconciliation(self) -> None:
        first = self.book.begin(TEAM, ("T1",), S, "start")
        alternate = Checkpoints(self.root / "alternate.db")
        second = alternate.begin(TEAM, ("T1",), S, "start")
        self.assertEqual(first.revision, second.revision)
        self.assertNotEqual(first.key, second.key)
        with self.assertRaises(Hold):
            alternate.reconcile(first.key, first.revision, "snapshot", confirmed=True)
        self.assertEqual(alternate.pending()[0]["status"], "running")

    def test_regrouping_cannot_bypass_an_interruption(self) -> None:
        cp = self.interrupted()
        for ids in (("T2",), ("T20", "T2", "W2", "T3")):
            with self.subTest(keys=ids), self.assertRaises(Hold):
                self.book.begin(TEAM, ids, V, "changed snapshot")
        self.book.reconcile(cp.key, cp.revision, "confirmed", confirmed=True)
        fresh = self.book.begin(TEAM, ("T2",), S, "confirmed")
        self.assertNotIn("E3", fresh.handoff)
