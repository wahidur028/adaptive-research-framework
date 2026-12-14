"""Independent review, evidence freshness, restart and disagreement checks."""

from __future__ import annotations

import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from arf_kernel.routing.models import VERIFIER, Hold, Outcome, Target
from arf_kernel.routing.policy import Grant
from arf_kernel.routing.review import Decision, Panel

PACKET = "Objective: compare cohorts. Evidence: A total of 18 records contain 2 exclusions, leaving 16."
PRODUCER = Grant(Target("codex", "sample-author"), "issuer-0", "id-0", True)
LEFT = Grant(Target("vllm", "review-1"), "issuer-1", "id-1", True)
RIGHT = Grant(Target("claude", "review-2"), "issuer-2", "id-2", True)
JUDGE = Grant(Target("ollama", "judge-3"), "issuer-3", "id-3", True)
REVIEWS = (LEFT, RIGHT)


def make_reply(
    grant: Grant,
    verdict: str = "accept",
    *,
    reason: str = "Independent recount matches the source table.",
    evidence: str = "A total of 18 records",
) -> Outcome:
    return Outcome(
        json.dumps({"verdict": verdict, "reason": reason, "evidence": evidence}),
        grant.target.model,
        grant.target.host,
    )


class PanelTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "panel.db"
        self.panel = Panel(self.path)
        self.revision = "submission-1"
        self.current = "submission-1"
        self.prompts: list[str] = []
        self.events: list[tuple[Grant, str]] = []
        self.votes = {g: "accept" for g in (*REVIEWS, JUDGE)}

    def ask(self, grant: Grant, role: str, prompt: str) -> Outcome:
        self.prompts.append(prompt)
        self.events.append((grant, role))
        return make_reply(grant, self.votes[grant], reason="Private finding from " + grant.target.model)

    def run_review(self, judge: Grant | None = None) -> Decision:
        return self.panel.run_panel(
            "T1",
            self.revision,
            PRODUCER.fingerprints,
            REVIEWS,
            judge,
            current=lambda: self.current,
            packet=PACKET,
            ask=self.ask,
        )

    def require(self, judge: Grant | None = None) -> Decision:
        return self.panel.require(
            "T1",
            self.revision,
            PRODUCER.fingerprints,
            REVIEWS,
            judge,
            packet=PACKET,
            current=lambda: self.current,
        )

    def test_independent_agreement_and_cached_receipt_after_restart(self) -> None:
        with self.assertRaises(Hold):
            self.require()
        result = self.run_review(JUDGE)
        self.assertEqual(result.verdict, "accept")
        self.assertEqual(self.prompts[0], self.prompts[1])
        self.assertNotIn("Private finding", self.prompts[1])
        self.assertNotIn(LEFT.target.model, self.prompts[1])
        self.assertEqual(self.events, [(LEFT, VERIFIER), (RIGHT, VERIFIER)])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.panel = Panel(self.path)
        self.assertEqual(self.require(), result)
        self.assertEqual(self.run_review(), result)
        self.assertEqual(len(self.events), 2)
        history = self.panel.history("T1")
        self.assertEqual(history[-1]["receipt"], result.receipt)
        self.assertEqual([r["model"] for r in history], ["review-1", "review-2"])
        self.assertEqual([r["outcome"] for r in history], ["pending", "accept"])
        for private in (LEFT.binding, LEFT.identity, PACKET, "Private finding", self.revision):
            self.assertNotIn(private, json.dumps(history))
            self.assertNotIn(private.encode(), self.path.read_bytes())
        self.assertEqual(self.panel.history("W1"), [])

    def test_disagreement_waits_until_approved_adjudicator(self) -> None:
        self.votes[LEFT] = "return"
        first = self.run_review()
        self.assertEqual(first.verdict, "disputed")
        with self.assertRaises(Hold):
            self.require()
        self.panel = Panel(self.path)
        self.assertEqual(self.run_review(), first)
        self.assertEqual(len(self.events), 2)
        final = self.run_review(JUDGE)
        self.assertEqual(final.verdict, "accept")
        self.assertEqual(self.require(JUDGE), final)
        self.assertEqual(self.events[-1], (JUDGE, "adjudicator"))
        self.assertEqual(len(self.events), 3)
        packet = json.loads(self.prompts[-1].splitlines()[-1])
        self.assertEqual({o["verdict"] for o in packet["opinions"]}, {"accept", "return"})
        for item in ("Private finding", LEFT.target.model, RIGHT.target.model, LEFT.binding, RIGHT.binding):
            self.assertNotIn(item, self.prompts[-1])
        with self.assertRaises(Hold):
            self.require()
        with self.assertRaises(Hold):
            self.require(replace(JUDGE, binding="new endpoint"))
        self.assertEqual(len(self.events), 3)

    def test_agreed_return_cannot_be_reopened_by_asking_again(self) -> None:
        self.votes[LEFT] = self.votes[RIGHT] = "return"
        self.assertEqual(self.run_review(JUDGE).verdict, "return")
        self.votes[LEFT] = self.votes[RIGHT] = "accept"
        self.assertEqual(self.run_review(JUDGE).verdict, "return")
        self.assertEqual(len(self.events), 2)
        with self.assertRaises(Hold):
            self.require(JUDGE)
        with self.assertRaises(Hold):
            self.panel.run_panel(
                "T1",
                self.revision,
                PRODUCER.fingerprints,
                (LEFT, JUDGE),
                None,
                packet=PACKET,
                current=lambda: self.current,
                ask=self.ask,
            )
        self.assertEqual(len(self.events), 2)

    def test_adjudicator_can_require_changes(self) -> None:
        self.votes[JUDGE] = self.votes[RIGHT] = "return"
        self.assertEqual(self.run_review(JUDGE).verdict, "return")
        self.assertEqual(len(self.events), 3)
        with self.assertRaises(Hold):
            self.require(JUDGE)

    def test_same_alias_another_endpoint_or_unknown_author_rejected_before_sharing(self) -> None:
        for authors, reviewers, judge in [
            (frozenset(), REVIEWS, None),
            (frozenset({"peer"}), REVIEWS, None),
            (PRODUCER.fingerprints, (LEFT, PRODUCER), None),
            (PRODUCER.fingerprints, (LEFT, replace(RIGHT, identity=LEFT.identity)), None),
            (PRODUCER.fingerprints, (LEFT, replace(RIGHT, target=Target("ollama", "REVIEW-1:latest"))), None),
            (PRODUCER.fingerprints, (LEFT, replace(RIGHT, mode="chat")), None),
            (PRODUCER.fingerprints, REVIEWS, RIGHT),
            (PRODUCER.fingerprints, REVIEWS, PRODUCER),
            (PRODUCER.fingerprints, REVIEWS, replace(JUDGE, identity=RIGHT.identity)),
        ]:
            with self.subTest(reviewers=reviewers, judge=judge), self.assertRaises(Hold):
                self.panel.run_panel(
                    "T1",
                    self.revision,
                    authors,
                    reviewers,
                    judge,
                    packet=PACKET,
                    current=lambda: self.current,
                    ask=self.ask,
                )
        self.assertEqual(self.events, [])

    def test_malformed_answers_cannot_pass_or_poison_a_retry(self) -> None:
        good = make_reply(LEFT)
        for response in [
            replace(good, reported_host="codex"),
            replace(good, reported_model="unknown"),
            replace(good, text="The task was done."),
            replace(
                good,
                text='{"verdict":"return","verdict":"accept","reason":"Complete check","evidence":"A total of 18 records"}',
            ),
            make_reply(LEFT, "verified"),
            make_reply(LEFT, reason="yes"),
            make_reply(LEFT, reason="password: PRIVATE_TOKEN"),
            make_reply(LEFT, evidence="The source reports 97 participants."),
        ]:
            with self.subTest(response=response), self.assertRaises(Hold):
                self.panel.run_panel(
                    "T1",
                    self.revision,
                    PRODUCER.fingerprints,
                    REVIEWS,
                    None,
                    packet=PACKET,
                    current=lambda: self.current,
                    ask=lambda *args, response=response: response,
                )
        self.assertEqual(self.panel.history("T1"), [])
        self.assertEqual(self.run_review().verdict, "accept")

    def test_hold_before_disclosing_a_credential_or_sending_an_empty_packet(self) -> None:
        for packet in (
            "",
            PACKET + '\n{"api_key":"private_credential"}',
            PACKET + "\nAuthorization: Bearer PRIVATE",
        ):
            with self.subTest(packet=packet), self.assertRaises(Hold):
                self.panel.run_panel(
                    "T1",
                    self.revision,
                    PRODUCER.fingerprints,
                    REVIEWS,
                    None,
                    packet=packet,
                    current=lambda: self.current,
                    ask=self.ask,
                )
        self.assertEqual(self.events, [])

    def test_changed_submission_stops_ongoing_review_and_invalidates_old_receipt(self) -> None:
        def change(grant: Grant, role: str, prompt: str) -> Outcome:
            if grant == RIGHT:
                self.current = "submission-2"
            return self.ask(grant, role, prompt)

        with self.assertRaises(Hold):
            self.panel.run_panel(
                "T1",
                self.revision,
                PRODUCER.fingerprints,
                REVIEWS,
                None,
                packet=PACKET,
                current=lambda: self.current,
                ask=change,
            )
        self.assertEqual(len(self.panel.history("T1")), 1)
        with self.assertRaises(Hold):
            self.require()
        self.revision = self.current
        self.assertEqual(self.run_review(), self.require())
        self.current = "submission-3"
        with self.assertRaises(Hold):
            self.require()
        self.revision = self.current
        self.run_review()
        with self.assertRaises(Hold):
            self.panel.require("T1", "submission-2", PRODUCER.fingerprints, REVIEWS, None, packet=PACKET)
        with self.assertRaises(Hold):
            self.panel.require(
                "T1", self.revision, PRODUCER.fingerprints, REVIEWS, None, packet=PACKET + " changed"
            )
        with self.assertRaises(Hold):
            self.panel.require("T1", self.revision, JUDGE.fingerprints, REVIEWS, None, packet=PACKET)

    def test_resume_after_interruption_only_requests_missing_vote(self) -> None:
        def interrupt(grant: Grant, role: str, prompt: str) -> Outcome:
            if grant == RIGHT:
                raise Hold("Model unavailable")
            return self.ask(grant, role, prompt)

        with self.assertRaises(Hold):
            self.panel.run_panel(
                "T1",
                self.revision,
                PRODUCER.fingerprints,
                REVIEWS,
                None,
                packet=PACKET,
                current=lambda: self.current,
                ask=interrupt,
            )
        with self.assertRaises(Hold):
            self.require()
        self.panel = Panel(self.path)
        self.assertEqual(self.run_review().verdict, "accept")
        self.assertEqual(self.events, [(LEFT, VERIFIER), (RIGHT, VERIFIER)])

    def test_integrity_check_and_link_protection(self) -> None:
        self.run_review()
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM opinions WHERE seq=2")
        with self.assertRaises(Hold):
            self.require()
        alias = self.path.with_suffix(".alias")
        alias.symlink_to(self.path)
        with self.assertRaises(Hold):
            Panel(alias).history("T1")

    def test_concurrent_panel_cannot_dispatch_duplicate_votes(self) -> None:
        def race(grant: Grant, role: str, prompt: str) -> Outcome:
            with ThreadPoolExecutor(1) as pool, self.assertRaises(Hold):
                pool.submit(self.run_review).result(timeout=2)
            return self.ask(grant, role, prompt)

        final = self.panel.run_panel(
            "T1",
            self.revision,
            PRODUCER.fingerprints,
            REVIEWS,
            None,
            packet=PACKET,
            current=lambda: self.current,
            ask=race,
        )
        self.assertEqual(final.verdict, "accept")
        self.assertEqual(len(self.events), 2)
