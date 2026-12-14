"""Contract doubles and fail-closed checks. This file does not replace ARF release tests."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import patch

from test_routing_core_policy import CAT, HYB, P, S, V

from arf_kernel import __version__
from arf_kernel.routing.arf018 import Arf018Study
from arf_kernel.routing.models import Hold
from arf_kernel.routing.policy import Catalog
from arf_kernel.routing.settings import Settings
from arf_kernel.routing.state import RoutingStore


class ContractTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = RoutingStore(self.root / "study.db")
        self.config = Settings.from_host(
            self.store,
            CAT,
            scope_id="one",
            context="turn-2",
            choice=SimpleNamespace(host=P.target.host, model=P.target.model, mode="tools"),
        )

    def test_stale_saved_pair_blocked_even_when_model_names_match(self) -> None:
        stamp = self.config.form()["expected"]
        for change in (
            replace(self.config, context="turn-3"),
            replace(self.config, scope_id="two"),
            replace(self.config, primary=S.target),
            replace(self.config, catalog=Catalog([P, S, replace(V, binding="changed account")])),
        ):
            with self.subTest(scope=change.scope_id), self.assertRaises(Hold):
                change.save(expected=stamp, value=HYB, consent=True)
        self.assertEqual(self.config.form()["revision"], 0)
        self.config.save(expected=stamp, value=HYB, consent=True)
        with self.assertRaises(Hold):
            self.config.save(expected=stamp, value={"mode": "single"}, consent=False)

    def test_chat_selection_shown_without_changing_access(self) -> None:
        config = Settings.from_host(
            self.store,
            CAT,
            scope_id="one",
            context="turn-2",
            choice=SimpleNamespace(host=P.target.host, model=P.target.model, mode="chat"),
        )
        form = config.form()
        self.assertEqual(form["primary"]["mode"], "chat")
        self.assertTrue(form["primary"]["disabled"])
        with self.assertRaises(Hold):
            config.save(expected=form["expected"], value=HYB, consent=True)
        config.save(expected=form["expected"], value={"mode": "single"}, consent=False)

    def test_refuse_old_host_before_opening_study(self) -> None:
        with (
            patch(
                "arf_kernel.routing.arf018.importlib.import_module",
                return_value=SimpleNamespace(__version__="0.8.7"),
            ) as module,
            self.assertRaisesRegex(Hold, "Expected an ARF"),
        ):
            Arf018Study(self.root, check=lambda: None)
        module.assert_called_once_with("arf_kernel")
        self.assertFalse(list(self.root.iterdir()))

    def test_missing_broker_is_a_hold(self) -> None:
        with (
            patch(
                "arf_kernel.routing.arf018.importlib.import_module",
                return_value=SimpleNamespace(__version__=__version__),
            ),
            self.assertRaisesRegex(Hold, "Required ARF operations"),
        ):
            Arf018Study(self.root, check=lambda: None)

    def test_submission_identity_stable_across_page_receipts(self) -> None:
        row: dict[str, Any] = {
            "id": "T4",
            "status": "submitted",
            "owner": "writing-team",
            "proof": {"files": {"o": "sha"}},
            "source_hash": "original",
            "history": [{"action": "submit", "revision": 3}],
        }
        closed = []
        host = Arf018Study.__new__(Arf018Study)
        host.root = self.root
        host.core = ModuleType("kernel_double")
        host.core.__dict__["Kernel"] = SimpleNamespace(
            open=lambda path: SimpleNamespace(store=SimpleNamespace(close=lambda: closed.append(1)))
        )
        host.checklist = ModuleType("checklist_double")
        host.checklist.__dict__["board"] = lambda kernel, fresh: {"items": [row]}
        revision = host.submission("T4")
        row["history"].append({"action": "read", "revision": 4})
        self.assertEqual(revision, host.submission("T4"))
        row["history"].append({"action": "submit", "revision": 6})
        self.assertNotEqual(revision, host.submission("T4"))
        row["status"] = "stale"
        with self.assertRaises(Hold):
            host.submission("T4")
        row.update(id="W4", team_stamp="work-1", status="submitted")
        first = host.submission("W4")
        row["team_stamp"] = "work-2"
        self.assertNotEqual(first, host.submission("W4"))
        self.assertEqual(len(closed), 6)
