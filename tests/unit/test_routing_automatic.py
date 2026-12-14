"""Exercise automatic dispatch through the kernel, checklist broker and persistent study limits.

Only the model replies are scripted. No external model, credentials or network are required.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from test_web import _study

from arf_kernel import checklist
from arf_kernel.kernel import Kernel, KernelError
from arf_kernel.routing.arf018 import Arf018Study
from arf_kernel.routing.benchmark import Benchmarks
from arf_kernel.routing.execution import Engine, bind
from arf_kernel.routing.models import LEAD, VERIFIER, Hold, Outcome, Target, Unavailable, Worker, WorkRequest
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.state import RoutingStore

TEAM = "research-team"
PRIVATE = "Private lead context: sample reporting dispute."


def _grant(name: str) -> Grant:
    return Grant(Target("ollama", name), f"approved-{name}", f"identity-{name}", True, local_attested=True)


PRIMARY = _grant("lead")
SPECIALIST = _grant("specialist")
ALTERNATE = _grant("alternate")
OVERRIDE = _grant("pinned")
REVIEW = _grant("reviewer")
UNSELECTED = _grant("aaa-inventory-only")
INVENTORY = (PRIMARY, SPECIALIST, ALTERNATE, OVERRIDE, REVIEW, UNSELECTED)


@dataclass
class _Probe:
    """Answer one synthetic case using a fresh tool receipt. Let the real grader score it."""

    binding: str
    mistakes: int
    reported_model: str = ""

    def __call__(self, r: WorkRequest) -> Outcome:
        assert r.role == TEAM and PRIVATE not in r.prompt
        ok, data = r.call("arf_read_probe", {"workload": TEAM})
        assert ok
        answers = {
            "receipt": json.loads(data)["receipt"],
            "participants": 47 if self.mistakes else 48,
            "range_source": "P1" if self.mistakes > 1 else "P2",
            "median_days": 7,
            "causal": False,
            "doi": None,
        }
        return Outcome(json.dumps(answers), self.reported_model or r.target.model, r.target.host)


def _tool(r: WorkRequest, name: str, **kwargs: Any) -> str:
    ok, reply = r.call(name, kwargs)
    assert ok, reply
    return reply


def _todo(r: WorkRequest, *args: str) -> dict[str, Any]:
    result = json.loads(_tool(r, "arf_command", args=["todo", *args]))
    assert isinstance(result, dict)
    return result


@dataclass
class _Worker:
    binding: str
    calls: list[tuple[str, Target]]

    def __call__(self, r: WorkRequest) -> Outcome:
        self.calls.append((r.role, r.target))
        r.check()
        tools = {tool["name"] for tool in r.tools}
        if r.role == LEAD:
            assert PRIVATE in r.prompt
            reply = _tool(r, "arf_assign_team", role=TEAM, task="Critical: Reconcile the sample count.")
            assert "T1 submitted" in reply
            reply = _tool(r, "arf_assign_team", role=VERIFIER, task="Verify T1")
            assert "T1 verified" in reply
        else:
            assert "arf_assign_team" not in tools and PRIVATE not in r.prompt
            assert "T1" in r.prompt
            row = _todo(r, "show", "T1")
            assert row["owner"] == TEAM and row["due"] == "decision"
            if r.role == TEAM:
                assert row["status"] == "pending"
                started = _todo(r, "start", "T1", "--stamp", row["stamp"])
                _tool(r, "arf_write_file", path="counts.md", text="Groups 20 + 28 = 48 participants.")
                _todo(
                    r,
                    "submit",
                    "T1",
                    "--stamp",
                    started["stamp"],
                    "--output",
                    "counts.md",
                    "--location",
                    "line 1",
                    "--note",
                    "Summed both group counts.",
                )
            else:
                assert r.role == VERIFIER and "arf_write_file" not in tools
                assert row["status"] == "submitted"
                assert "20 + 28 = 48" in _tool(r, "arf_read_file", path="counts.md")
                _todo(
                    r,
                    "verify",
                    "T1",
                    "--stamp",
                    row["stamp"],
                    "--note",
                    "Independently added both group counts and checked the total.",
                )
        return Outcome("Check the recorded task state.", r.target.model, r.target.host)


class _Session:
    def __init__(self, root: Path) -> None:
        self.study = Arf018Study(root, check=lambda: None)
        self.folder = root / ".arf" / "continuity" / "routing"
        self.store = RoutingStore(self.folder / "settings.db")
        self.benchmarks = Benchmarks(self.folder / "benchmarks.db")
        self.catalog = Catalog(INVENTORY)
        self.calls: list[tuple[str, Target]] = []
        self.workers: dict[str, Worker] = {}
        for grant in INVENTORY:
            bind(self.workers, grant, _Worker(grant.binding, self.calls))

    def configure(self, attempts: int, *, override: bool = False) -> None:
        value: dict[str, Any] = {
            "mode": "hybrid",
            "specialist": SPECIALIST.target.as_dict(),
            "verification": REVIEW.target.as_dict(),
            "automation": {
                "automatic": True,
                "fallback": {"specialist": ALTERNATE.target.as_dict()},
                "limits": {"study_attempts": attempts},
            },
        }
        if override:
            value["overrides"] = {TEAM: OVERRIDE.target.as_dict()}
        preview = self.store.preview(
            value, expected=0, primary=PRIMARY.target, catalog=self.catalog, context="study"
        )
        selected = self.store.confirm(
            preview["nonce"], consent=True, primary=PRIMARY.target, catalog=self.catalog, context="study"
        )
        assert selected == self.store.snapshot(PRIMARY.target, self.catalog)

    def measure(self, grant: Grant, mistakes: int = 0) -> None:
        result = self.benchmarks.run(
            grant, _Probe(grant.binding, mistakes), TEAM, approved=True, check=self.study.check
        )
        assert result["score"] == 100 - 16 * mistakes

    def run(self) -> None:
        engine = Engine(
            self.store, self.study, lambda: self.catalog, self.workers, benchmarks=self.benchmarks
        )
        engine.run(self.store.snapshot(PRIMARY.target, self.catalog), PRIVATE)


@pytest.fixture
def kernel(tmp_path: Path) -> Iterator[Kernel]:
    k = _study(tmp_path)
    try:
        yield k
    finally:
        k.store.close()


@pytest.mark.parametrize(
    ("override", "alternate_errors", "chosen"),
    [(False, 0, ALTERNATE), (False, 2, SPECIALIST), (True, 0, OVERRIDE)],
)
def test_automatic_routes_use_approved_scores_and_preserve_verification(
    kernel: Kernel, override: bool, alternate_errors: int, chosen: Grant
) -> None:
    session = _Session(kernel.root)
    session.configure(3, override=override)
    session.measure(UNSELECTED)  # A perfect score never authorizes sharing study data.
    session.measure(SPECIALIST, 1)
    session.measure(ALTERNATE, alternate_errors)
    session.measure(OVERRIDE, 1)
    session.run()
    assert session.calls == [(LEAD, PRIMARY.target), (TEAM, chosen.target), (VERIFIER, REVIEW.target)]
    history = session.store.history()
    assert [(e["role"], e["model"]) for e in history if e["event"] == "routed"] == [
        (role, target.model) for role, target in session.calls
    ]
    assert PRIVATE not in json.dumps(history)
    view = checklist.board(kernel)
    assert view["summary"]["verified"] == 1 and view["summary"]["open"] == 0
    assert view["items"][0]["status"] == "verified"
    kernel.brief_confirm(1)
    assert kernel.store.verify().ok


@pytest.mark.parametrize(("attempts", "status"), [(1, "pending"), (2, "submitted")])
def test_study_attempt_ceiling_survives_reopen_without_closing_tasks(
    kernel: Kernel, attempts: int, status: str
) -> None:
    session = _Session(kernel.root)
    session.configure(attempts)
    session.measure(ALTERNATE)
    with pytest.raises(Hold):
        session.run()
    assert session.calls == [(LEAD, PRIMARY.target), (TEAM, ALTERNATE.target)][:attempts]
    reopened = _Session(kernel.root)
    with pytest.raises(Hold):
        reopened.run()
    assert reopened.calls == []
    view = checklist.board(kernel)
    assert [(r["id"], r["status"]) for r in view["items"]] == [("T1", status)]
    assert view["summary"]["verified"] == 0
    with pytest.raises(KernelError, match="required tasks"):
        kernel.brief_confirm(1)


def test_missing_or_failed_measurements_cannot_expand_the_approved_pool(kernel: Kernel) -> None:
    session = _Session(kernel.root)
    session.configure(3)
    session.measure(SPECIALIST, 2)
    session.measure(UNSELECTED)
    with pytest.raises(Hold):
        session.run()
    assert session.calls == [(LEAD, PRIMARY.target)]
    assert checklist.board(kernel)["items"][0]["status"] == "pending"
    with pytest.raises(KernelError, match="required tasks"):
        kernel.brief_confirm(1)


def test_benchmark_for_cli_alias_requires_the_pinned_provider_model(tmp_path: Path) -> None:
    grant = Grant(Target("claude", "sonnet"), "test-account", "claude-sonnet-test-1", True)
    bench = Benchmarks(tmp_path / "benchmarks.db")
    probe = _Probe(grant.binding, 0, grant.identity)
    result = bench.run(grant, probe, TEAM, approved=True, check=lambda: None)
    assert result["passed"]
    assert bench.rank([grant], TEAM) == [grant]
    assert bench.result(replace(grant, identity="claude-sonnet-test-2"), TEAM) is None
    with pytest.raises(Hold, match="model"):
        bench.run(grant, _Probe(grant.binding, 0), TEAM, approved=True, check=lambda: None)
    assert bench.rank([grant], TEAM) == []


@pytest.mark.parametrize("changed", [True, False])
def test_automatic_fallback_rechecks_eligibility_before_disclosure(kernel: Kernel, changed: bool) -> None:
    session = _Session(kernel.root)
    session.configure(4)
    session.measure(SPECIALIST)
    session.measure(ALTERNATE, 1)

    class Interrupted:
        binding = SPECIALIST.binding

        def __call__(self, request: WorkRequest) -> Outcome:
            session.calls.append((request.role, request.target))
            if changed:
                # A second, researcher-authorized measurement now disqualifies the fallback.
                session.measure(ALTERNATE, 2)
            raise Unavailable("No worker capacity.")

    session.workers[SPECIALIST.stamp] = Interrupted()
    expected = [(LEAD, PRIMARY.target), (TEAM, SPECIALIST.target)]
    if changed:
        with pytest.raises(Hold):
            session.run()
        assert session.calls == expected
        assert checklist.board(kernel)["items"][0]["status"] == "pending"
    else:
        session.run()
        assert session.calls == [*expected, (TEAM, ALTERNATE.target), (VERIFIER, REVIEW.target)]
        assert checklist.board(kernel)["summary"]["verified"] == 1
