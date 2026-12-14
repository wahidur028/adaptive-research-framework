"""Regression and negative cases for routing permissions, upgrade and settings persistence."""

from __future__ import annotations

import json
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from arf_kernel.routing.arf018 import primary_for_tools
from arf_kernel.routing.execution import run_turn
from arf_kernel.routing.models import LEAD, PRODUCERS, Hold, Outcome, Target
from arf_kernel.routing.policy import Catalog, Grant, Hybrid, Roles
from arf_kernel.routing.state import RoutingStore, Selection

Json = dict[str, Any]
TEAM = "research-team"
REVIEW = "evidence-verifier"
ADJ = "adjudicator"
REVIEWERS = frozenset(
    {
        REVIEW,
        ADJ,
        "red-team",
        "code-validation",
        "devils-advocate",
        "contribution-panel",
        "design-reviewer",
        "fixture-referee",
        "fixture-panel",
        "fixture-chair",
        "fixture-editor",
    }
)
ROLES = Roles(REVIEWERS)


def grant(name: str, host: str = "ollama") -> Grant:
    return Grant(Target(host, name), f"endpoint-{host}", "identity-" + name, True, local_attested=True)


P = grant("primary")
S = grant("specialist", "vllm")
V = grant("verifier")
A = grant("adjudicator", "vllm")
C = grant("coding", "codex")
CAT = Catalog([P, S, V, A, C])
HYB: Json = {"mode": "hybrid", "specialist": S.target.as_dict(), "verification": V.target.as_dict()}


def configure(store: RoutingStore, opts: Json = HYB) -> Selection:
    revision = store.editor(P.target, CAT)["revision"]
    preview = store.preview(opts, expected=revision, primary=P.target, catalog=CAT, context="snapshot")
    return store.confirm(preview["nonce"], consent=True, primary=P.target, catalog=CAT, context="snapshot")


class RoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = RoutingStore(self.root / "study" / "routing.db")
        self.default = RoutingStore(self.root / "settings.db", "global")

    def test_rejected_first_preview_does_not_poison_a_new_study(self) -> None:
        with self.assertRaises(Hold):
            self.store.preview(HYB, expected=1, primary=P.target, catalog=CAT, context="snapshot")
        reopened = RoutingStore(self.store.path)
        initial = reopened.editor(P.target, CAT)
        self.assertEqual(initial["revision"], 0)
        self.assertEqual(initial["value"], {"mode": "single"})
        self.assertFalse(initial["busy"])
        self.assertEqual(reopened.history(), [])
        self.assertEqual(configure(reopened).revision, 1)

    def test_legacy_entry_point_runs_once_with_no_model_selected(self) -> None:
        empty = Catalog([])
        selection = self.store.snapshot(None, empty)
        self.assertIsNone(self.store.editor(None, empty)["primary"])
        calls = []

        def original() -> Outcome:
            calls.append("only")
            return Outcome("Same result", "", "")

        result = run_turn(self.store, selection, single=original)
        self.assertEqual(calls, ["only"])
        self.assertEqual(result.text, "Same result")
        self.assertEqual([event["event"] for event in self.store.history()], ["start", "end"])

    def test_grants_and_roles(self) -> None:
        roles = Roles.from_arf(
            SimpleNamespace(LEAD=LEAD, PRODUCERS=PRODUCERS, REVIEWERS=REVIEWERS, TEAMS=PRODUCERS | REVIEWERS)
        )
        plan = configure(self.store, {**HYB, "overrides": {"coding-team": C.target.as_dict()}}).plan
        assert plan
        for role in PRODUCERS | REVIEWERS | {LEAD}:
            expected = P if role == LEAD else V if role in REVIEWERS else C if role == "coding-team" else S
            self.assertEqual(plan.select(roles, role), expected)
        with self.assertRaises(Hold):
            plan.select(roles, "role-from-prompt")
        with self.assertRaises(Hold):
            Roles(REVIEWERS | {TEAM})

    def test_no_arbitrary_provider_model_or_role(self) -> None:
        update: Json
        for update in (
            {"mode": "automatic"},
            {"mode": "single"},
            {"specialist": {}},
            {"primary": C.target.as_dict()},
            {"overrides": {REVIEW: S.target.as_dict()}},
            {"overrides": {LEAD: C.target.as_dict()}},
            {"overrides": {"unknown": C.target.as_dict()}},
            {"overrides": {"coding-team": V.target.as_dict()}},
            {"verification": P.target.as_dict()},
            {"verification": S.target.as_dict()},
            {"verification": {"host": "vllm", "model": "undiscovered"}},
            {"second_verifier": V.target.as_dict()},
            {"verification": {**V.target.as_dict(), "api_key": "x"}},
        ):
            with self.subTest(update=update), self.assertRaises(Hold):
                configure(self.store, {**HYB, **update})
        self.assertEqual(self.store.snapshot(None, CAT).revision, 0)
        with self.assertRaises(Hold):
            Hybrid.resolve(HYB, None, CAT)

    def test_unsupported_models_and_aliases(self) -> None:
        for invalid in (
            replace(V, mode="chat"),
            replace(V, tools=False),
            replace(V, kind="embedding"),
            grant("nomic-embed-text:latest"),
            grant("default"),
            grant("auto"),
            grant("PRIMARY:latest", "vllm"),
            replace(V, identity=S.identity),
        ):
            catalog = Catalog([P, S, invalid])
            with self.subTest(target=invalid), self.assertRaises(Hold):
                Hybrid.resolve({**HYB, "verification": invalid.target.as_dict()}, P.target, catalog)
        with self.assertRaises(Hold):
            Catalog([P, P])

    def test_local_endpoint_is_not_local_assurance(self) -> None:
        grants = [P, S, V, C, grant("example:cloud"), replace(A, local_attested=False)]
        catalog = Catalog(grants, local_only=True)
        self.assertEqual(
            {item["model"] for item in catalog.inventory()}, {"primary", "specialist", "verifier"}
        )
        with self.assertRaises(Hold):
            Hybrid.resolve({**HYB, "specialist": C.target.as_dict()}, P.target, catalog)

    def test_copy_defaults_only_at_study_creation(self) -> None:
        configured = configure(self.default)
        existing = RoutingStore(self.root / "old.db")
        self.assertIsNone(existing.snapshot(P.target, CAT).plan)
        self.store.initialize_new(self.default, P.target, CAT)
        self.assertEqual(configured.stamp, self.store.snapshot(P.target, CAT).stamp)
        configure(self.default, {"mode": "single"})
        self.assertIsNone(self.default.snapshot(P.target, CAT).plan)
        self.assertIsNotNone(RoutingStore(self.store.path).snapshot(P.target, CAT).plan)
        with self.assertRaises(Hold):
            self.store.initialize_new(self.default, P.target, CAT)
        with self.assertRaises(Hold):
            RoutingStore(self.default.path).snapshot(P.target, CAT)

    def test_no_silent_retarget_or_fallback(self) -> None:
        selection = configure(self.store)
        with self.assertRaises(Hold):
            self.store.snapshot(A.target, CAT)
        with self.assertRaises(Hold):
            self.store.snapshot(P.target, Catalog([P, S]))
        with self.assertRaises(Hold):
            self.store.snapshot(P.target, Catalog([P, S, replace(V, binding="different endpoint")]))
        self.assertEqual(selection, self.store.snapshot(P.target, CAT))
        self.assertIsNone(configure(self.store, {"mode": "single"}).plan)

    def test_confirmed_preview_binds_state_and_user_consent(self) -> None:
        nonce = self.store.preview(HYB, expected=0, primary=P.target, catalog=CAT, context="study")["nonce"]
        options: Json = {"context": "study", "consent": True, "primary": P.target, "catalog": CAT}
        for change in ({"context": "changed"}, {"consent": False}, {"consent": "yes"}, {"primary": A.target}):
            with self.assertRaises(Hold):
                self.store.confirm(nonce, **{**options, **change})
        other = RoutingStore(self.root / "other.db")
        with self.assertRaises(Hold):
            other.confirm(nonce, **options)
        with (
            patch("arf_kernel.routing.state.time.time", return_value=time.time() + 360),
            self.assertRaises(Hold),
        ):
            self.store.confirm(nonce, **options)
        self.store.confirm(nonce, **options)
        with self.assertRaises(Hold):
            self.store.confirm(nonce, **options)

    def test_concurrent_form_submissions(self) -> None:
        previews = [
            self.store.preview(value, expected=0, primary=P.target, catalog=CAT, context="same")
            for value in [HYB, {**HYB, "specialist": C.target.as_dict()}]
        ]

        def commit(p: Json) -> bool:
            try:
                self.store.confirm(p["nonce"], primary=P.target, catalog=CAT, context="same", consent=True)
            except Hold:
                return False
            return True

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(commit, previews)), [False, True])

    def test_interrupted_turn_holds_until_reconciled(self) -> None:
        selected = configure(self.store)
        old = self.store.preview(
            {"mode": "single"}, expected=1, primary=P.target, catalog=CAT, context="test"
        )
        with self.store.turn(selected) as token:
            current = RoutingStore(self.store.path)
            self.assertTrue(current.editor(P.target, CAT)["busy"])
            with self.assertRaises(Hold), current.turn(selected):
                pass
            with self.assertRaises(Hold):
                configure(current, {"mode": "single"})
            with self.assertRaises(Hold):
                current.release_interrupted("wrong", confirmed_stopped=True)
            with self.assertRaises(Hold):
                current.release_interrupted(current.interrupted(), confirmed_stopped=False)
            current.release_interrupted(current.interrupted(), confirmed_stopped=True)
            with self.assertRaises(Hold):
                self.store.check(token)
        with self.assertRaises(Hold):
            self.store.confirm(old["nonce"], primary=P.target, catalog=CAT, context="test", consent=True)
        self.assertEqual(self.store.interrupted(), "")

    def test_revision_bound_provenance(self) -> None:
        selection = configure(self.store)
        assert selection.plan
        with self.store.turn(selection) as token:
            self.store.record_author(token, "T1version1", V)
            with self.assertRaises(Hold):
                self.store.record_author(token, "T1version1", S)
        reopened = RoutingStore(self.store.path)
        with self.assertRaises(Hold):
            reopened.authors(("T1version2",))
        prior = reopened.authors(("T1version1",))
        with self.assertRaises(Hold):
            selection.plan.select(ROLES, ADJ, prior)
        selected = configure(self.store, {**HYB, "second_verifier": A.target.as_dict()})
        assert selected.plan
        self.assertEqual(selected.plan.select(ROLES, ADJ, prior), A)
        with self.assertRaises(Hold):
            selected.plan.select(ROLES, ADJ, prior | A.fingerprints)
        self.assertNotIn("T1version1", json.dumps(reopened.history()))

    def test_stale_single_never_runs_and_active_single_cannot_switch(self) -> None:
        prior = self.store.snapshot(P.target, CAT)

        def native() -> Outcome:
            with self.assertRaises(Hold):
                configure(self.store)
            return Outcome("Single", P.target.model, P.target.host)

        run_turn(self.store, prior, single=native)
        configure(self.store)
        with self.assertRaises(Hold):
            run_turn(self.store, prior, single=lambda: self.fail("Stale native execution"))

    def test_missing_or_empty_study_record_fails_closed(self) -> None:
        for case in ["missing", "empty", "marker", "mismatch"]:
            store = RoutingStore(self.root / (case + ".db"))
            configure(store)
            if case == "missing":
                store.path.unlink()
            elif case == "empty":
                store.path.write_bytes(b"")
            elif case == "marker":
                store.marker.unlink()
            else:
                store.marker.write_text("0" * 64)
            with self.subTest(case=case), self.assertRaises(Hold):
                RoutingStore(store.path).snapshot(P.target, CAT)

    def test_chat_pin_cannot_gain_tools_from_inventory(self) -> None:
        for mode in ("chat", "", None):
            choice = SimpleNamespace(host="ollama", model=P.target.model, mode=mode)
            self.assertIsNone(primary_for_tools(choice))
            with self.assertRaises(Hold):
                Hybrid.resolve(HYB, primary_for_tools(choice), CAT)
        self.assertIsNone(primary_for_tools(SimpleNamespace(host="codex", model="")))
        self.assertEqual(
            primary_for_tools(SimpleNamespace(host="ollama", model="primary", mode="tools")), P.target
        )
