"""Native host adapter for ARF. No auto-install, config mutation or hook replacement.

The application supplies a managed, authenticated study root, a cancellation and
revision guard, and its existing study/assistant controls. Importing this module
alone never opens a study.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import Any

from .. import __version__
from .models import LEAD, Hold, Target
from .policy import Roles, digest


def primary_for_tools(choice: Any) -> Target | None:
    """Resolve the actual study selection. A chat-only pin must never gain tools."""
    if not getattr(choice, "model", "") or getattr(choice, "mode", None) == "chat":
        return None
    if choice.host in {"ollama", "vllm"} and getattr(choice, "mode", None) != "tools":
        return None
    return Target(choice.host, choice.model)


class Arf018Study:
    def __init__(self, root: Path, *, check: Callable[[], None]) -> None:
        self.root = root.resolve(strict=True)
        self.host_check = check
        self.host_check()
        try:
            package = importlib.import_module("arf_kernel")
            if getattr(package, "__version__", "") != __version__:
                raise Hold(f"Expected an ARF {__version__} host. No study changes made.")
            self.permissions = self._module("permissions", "LEAD", "PRODUCERS", "TEAMS", "REVIEWERS")
            self.roles = Roles.from_arf(self.permissions)
            self.core = self._module("kernel", "Kernel")
            self.broker = self._module("codex_tools", "tools", "instructions", "StudyTools")
            self.checklist = self._module(
                "checklist", "board", "delegate", "delegation_status", "local_summary"
            )
        except (ImportError, AttributeError) as exc:
            raise Hold("The required ARF host modules are unavailable.") from exc
        if self.core.Kernel.find_root(self.root) != self.root:
            raise Hold("Use an authorized study root.")
        self.check()

    @staticmethod
    def _module(name: str, *fields: str) -> ModuleType:
        module = importlib.import_module("arf_kernel." + name)
        if not all(hasattr(module, field) for field in fields):
            raise Hold("Required ARF operations are missing. Check the integration.")
        return module

    @contextmanager
    def _open(self) -> Iterator[Any]:
        kernel = self.core.Kernel.open(self.root)
        try:
            yield kernel
        finally:
            kernel.store.close()

    def check(self) -> None:
        self.host_check()
        with self._open() as k:
            k._agent_may_act(k.state())

    def tools(self, role: str) -> tuple[dict[str, Any], ...]:
        self.roles.category(role)
        return tuple(self.broker.tools(role))

    def instructions(self, role: str) -> str:
        self.roles.category(role)
        text: str = self.broker.instructions(role)
        return text.replace("inside Codex", "in an ARF-managed model session").replace(
            "separate Codex context", "separate ARF worker context"
        ) + (
            "\nUse structured tools only. Omit arf and --as in command arguments. Never choose a provider or "
            "change roles. For independent task verification the lead must assign a separate "
            "Verify order. Review the study list and the local list on entry and before giving results."
        )

    def delegate(self, role: str, order: str) -> tuple[str, ...]:
        self.check()
        self.roles.category(role)
        if role == LEAD:
            raise Hold("The lead cannot assign itself as a team.")
        with self._open() as k:
            return tuple(self.checklist.delegate(k, role, order))

    def summary(self, role: str, ids: tuple[str, ...]) -> str:
        self.roles.category(role)
        with self._open() as k:
            view = self.checklist.board(k)
            if role == LEAD:
                return str(self.checklist.local_summary(view, role))
            return str(self.checklist.delegation_status(view, role, list(ids)))

    def snapshot(self, role: str, ids: tuple[str, ...]) -> str:
        with self._open() as k:
            return digest([role, ids, k.store.head().hash, self.checklist.board(k, fresh=True)["stamp"]])

    def packet(self, key: str) -> str:
        from ..routing_evidence import packet

        return packet(self.root, key)

    def submission(self, key: str) -> str:
        with self._open() as k:
            return self._revision(self.checklist.board(k, fresh=True), key)

    def return_revision(self, role: str, key: str, revision: str, receipt: str) -> None:
        """A negative panel must send even a W assignment back for revision.
        Only the regular verifier can sign off. Disputes stay submitted.
        """
        self.check()
        with self._open() as k, k.store.transaction():
            board = self.checklist.board(k, fresh=True)
            if self._revision(board, key) != revision:
                raise Hold("The panel evaluated a different submission. Review the new evidence.")
            task = next(t for t in board["items"] if t["id"] == key)
            self.checklist.act(
                k,
                role,
                key,
                "return",
                task["stamp"],
                note="Panel requested revision. Review receipt " + receipt,
            )

    @staticmethod
    def _revision(view: dict[str, Any], key: str) -> str:
        row = next((item for item in view["items"] if item["id"] == key), None)
        if not row or row["status"] != "submitted" or not row.get("proof", {}).get("files"):
            raise Hold("This task is no longer the submitted revision. Recheck the evidence.")
        # A PDF read by the verifier changes the row stamp and page receipts.
        # The producer's submission revision itself must remain stable.
        if key.startswith("T"):
            version = next((e["revision"] for e in reversed(row["history"]) if e["action"] == "submit"), None)
        elif key.startswith("W"):
            version = row.get("team_stamp")
        else:
            version = None
        if not version:
            raise Hold("The owner submission has no stable revision.")
        return digest([key, row["owner"], version, row.get("source_hash"), row["proof"]])

    def call(self, role: str, name: str, params: dict[str, Any]) -> tuple[bool, str]:
        self.check()
        self.roles.category(role)
        if name == "arf_assign_team":
            raise Hold("Assignment must go through the central model router.")
        # No downstream delegate. No CLI --as arguments or direct file permissions
        # are supplied here. The host broker binds role and applies all native checks.
        ok, result = self.broker.StudyTools(self.root, role).call(name, params)
        return bool(ok), str(result)
