"""An explicit transport outage may use one approved backup. It may never repeat a write."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from test_web import _study

from arf_kernel import checklist, continuity, memory
from arf_kernel.kernel import Kernel
from arf_kernel.routing.arf018 import Arf018Study
from arf_kernel.routing.continuity import Checkpoints
from arf_kernel.routing.execution import Engine, bind
from arf_kernel.routing.models import LEAD, Hold, Outcome, Target, Unavailable, Worker, WorkRequest
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.state import RoutingStore, Selection

TEAM = "coding-team"
PRIVATE = "The lead's private question"


def _grant(name: str) -> Grant:
    return Grant(Target("ollama", name), f"approved-{name}", f"identity-{name}", True, local_attested=True)


P, S, V, B, C = (_grant(name) for name in ("primary", "specialist", "reviewer", "backup", "alternate"))
MODELS = (P, S, V, B, C)


def _unavailable(r: WorkRequest) -> None:
    raise Unavailable("Worker reached its usage limit")


def _assign(r: WorkRequest) -> None:
    ok, reply = r.call("arf_assign_team", {"role": TEAM, "task": "Critical: Check the sample count."})
    assert ok, reply


@dataclass
class _Worker:
    binding: str
    calls: list[WorkRequest]
    action: Callable[[WorkRequest], None]
    mismatch: bool

    def __call__(self, r: WorkRequest) -> Outcome:
        self.calls.append(r)
        r.check()
        self.action(r)
        return Outcome(
            "Check the evidence.", "unexpected" if self.mismatch else r.target.model, r.target.host
        )


class _Run:
    def __init__(self, k: Kernel) -> None:
        self.k = k
        self.study = Arf018Study(k.root, check=lambda: None)
        self.store = RoutingStore(memory.local(k, "routing/settings.db"))
        self.cp = Checkpoints(memory.local(k, "routing/checkpoints.db"))
        self.catalog = Catalog(MODELS)
        self.calls: list[WorkRequest] = []
        self.workers: dict[str, Worker] = {}

    def configure(self, backups: dict[str, Grant], *, consent: bool = True) -> Selection:
        value: dict[str, Any] = {
            "mode": "hybrid",
            "specialist": S.target.as_dict(),
            "verification": V.target.as_dict(),
            "automation": {"fallback": {name: grant.target.as_dict() for name, grant in backups.items()}},
        }
        preview = self.store.preview(
            value, expected=0, primary=P.target, catalog=self.catalog, context="study"
        )
        return self.store.confirm(
            preview["nonce"], consent=consent, primary=P.target, catalog=self.catalog, context="study"
        )

    def worker(
        self, grant: Grant, action: Callable[[WorkRequest], None] = lambda r: None, *, mismatch: bool = False
    ) -> None:
        bind(self.workers, grant, _Worker(grant.binding, self.calls, action, mismatch))

    def run(self, selected: Selection) -> Outcome:
        engine = Engine(self.store, self.study, lambda: self.catalog, self.workers, checkpoints=self.cp)
        return engine.run(selected, PRIVATE)

    @property
    def attempts(self) -> list[tuple[str, Target]]:
        return [(req.role, req.target) for req in self.calls]


@pytest.fixture
def run(tmp_path: Path) -> Iterator[_Run]:
    k = _study(tmp_path)
    try:
        yield _Run(k)
    finally:
        k.store.close()


def test_lead_can_resume_once_with_explicitly_approved_backup(run: _Run) -> None:
    selected = run.configure({"primary": B})
    run.worker(P, _unavailable)
    run.worker(B)
    assert run.run(selected).reported_model == B.target.model
    assert run.attempts == [(LEAD, P.target), (LEAD, B.target)]
    assert "Worker handoff" in run.calls[-1].prompt
    assert not run.cp.pending() and not run.store.interrupted()
    assert PRIVATE not in json.dumps(run.store.history())
    assert run.store.snapshot(P.target, run.catalog) == selected
    assert continuity.snapshot(run.k)["routing"]["mode"] == "hybrid"
    with pytest.raises(Hold):
        run.calls[0].check()


def test_specialist_fallback_keeps_the_assignment_and_private_context_separate(run: _Run) -> None:
    selected = run.configure({"specialist": B, "primary": C})
    run.worker(P, _assign)
    run.worker(S, _unavailable)
    run.worker(B)
    run.worker(C)
    assert run.run(selected).reported_model == P.target.model
    assert run.attempts == [(LEAD, P.target), (TEAM, S.target), (TEAM, B.target)]
    assert all(PRIVATE not in r.prompt and "T1" in r.prompt for r in run.calls[1:])
    assert "Worker handoff" in run.calls[-1].prompt
    assert "arf_assign_team" not in {tool["name"] for tool in run.calls[-1].tools}
    assert not run.cp.pending()
    items = checklist.board(run.k)["items"]
    assert [(r["id"], r["owner"], r["status"]) for r in items] == [("T1", TEAM, "pending")]


@pytest.mark.parametrize("side_effect", ["write", "delegation"])
def test_no_replay_after_effect_even_if_the_transport_then_runs_out(run: _Run, side_effect: str) -> None:
    selected = run.configure({"primary": B})

    def lead(r: WorkRequest) -> None:
        if side_effect == "write":
            ok, reply = r.call("arf_write_file", {"path": "draft.md", "text": "One draft."})
            assert ok, reply
        else:
            _assign(r)
        _unavailable(r)

    run.worker(P, lead)
    run.worker(S)
    run.worker(B)
    with pytest.raises(Hold):
        run.run(selected)
    assert B.target not in [r.target for r in run.calls]
    assert run.cp.pending(LEAD)
    if side_effect == "write":
        assert (run.k.root / "draft.md").read_text().strip() == "One draft."
    else:
        assert [r["id"] for r in checklist.board(run.k)["items"]] == ["T1"]


@pytest.mark.parametrize(
    "cause", ["permission", "denied-read", "mismatch", "ordinary", "revoked", "binding", "omitted"]
)
def test_fallback_cannot_bypass_authority_or_identity_checks(run: _Run, cause: str) -> None:
    selected = run.configure({} if cause == "omitted" else {"primary": B})

    def lead(r: WorkRequest) -> None:
        if cause == "permission":
            r.call("arf_command", {"args": ["--as", TEAM, "todo", "list"]})
        elif cause == "denied-read":
            ok, _ = r.call("arf_read_file", {"path": ".arf/record.db"})
            assert not ok
            _unavailable(r)
        elif cause == "ordinary":
            raise Hold("An ordinary failure is not an outage.")
        elif cause in {"revoked", "binding", "omitted"}:
            if cause == "revoked":
                run.catalog = Catalog([P, S, V, C])
            if cause == "binding":
                run.catalog = Catalog([P, S, V, replace(B, binding="different-endpoint"), C])
            _unavailable(r)

    run.worker(P, lead, mismatch=cause == "mismatch")
    run.worker(B)
    with pytest.raises(Hold):
        run.run(selected)
    assert run.attempts == [(LEAD, P.target)] and not run.store.interrupted()
    assert not checklist.board(run.k)["items"]


def test_exhausted_specialist_backup_cannot_trigger_an_extra_lead_attempt(run: _Run) -> None:
    selected = run.configure({"specialist": B, "primary": C})
    run.worker(P, _assign)
    run.worker(S, _unavailable)
    run.worker(B, _unavailable)
    run.worker(C)
    with pytest.raises(Hold):
        run.run(selected)
    assert run.attempts == [(LEAD, P.target), (TEAM, S.target), (TEAM, B.target)]
    assert run.cp.pending(TEAM) and len(checklist.board(run.k)["items"]) == 1


def test_return_to_designated_worker_after_backup_failure_requires_reconciliation(run: _Run) -> None:
    selected = run.configure({"primary": B})
    run.worker(P, _unavailable)
    run.worker(B, _unavailable)
    with pytest.raises(Hold):
        run.run(selected)
    assert run.attempts == [(LEAD, P.target), (LEAD, B.target)]
    run.workers.clear()
    run.worker(P)
    with pytest.raises(Hold):
        run.run(selected)
    assert len(run.calls) == 2
    (row,) = run.cp.pending(LEAD)
    run.cp.reconcile(row["key"], row["revision"], run.study.snapshot(LEAD, ()), confirmed=True)
    assert run.run(selected).reported_model == P.target.model
    assert "reconciled" in run.calls[-1].prompt
    assert not run.cp.pending()


def test_first_rejected_checkpoint_does_not_leave_a_broken_study(run: _Run) -> None:
    with pytest.raises(Hold):
        run.cp.begin(LEAD, (), B, "first", fallback=True, approved=True)
    reopened = Checkpoints(run.cp.path)
    assert not reopened.pending()
    cp = reopened.begin(LEAD, (), P, "first")
    reopened.finish(cp, "first", ok=True)
    assert not reopened.pending()


@pytest.mark.parametrize(
    "backups",
    [
        {"primary": P},
        {"specialist": S},
        {"verification": V},
        {"specialist": V},
        {"verification": P},
        {"primary": B, "verification": B},
        {"primary": _grant("unapproved")},
        {"unregistered": B},
    ],
)
def test_invalid_backup_cannot_be_confirmed(run: _Run, backups: dict[str, Grant]) -> None:
    with pytest.raises(Hold):
        run.configure(backups)
    assert run.store.snapshot(P.target, run.catalog).revision == 0


def test_no_backup_without_explicit_consent(run: _Run) -> None:
    with pytest.raises(Hold):
        run.configure({"primary": B}, consent=False)
    assert run.store.snapshot(P.target, run.catalog).revision == 0
