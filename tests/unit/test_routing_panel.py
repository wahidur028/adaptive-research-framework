"""A real study, role broker and checklist with deterministic in-process model replies."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from test_018_checklist import row
from test_web import _study

from arf_kernel import checklist as c
from arf_kernel.routing.arf018 import Arf018Study
from arf_kernel.routing.execution import Engine, bind
from arf_kernel.routing.models import Hold, Outcome, Target, Worker, WorkRequest
from arf_kernel.routing.policy import Catalog, Grant
from arf_kernel.routing.review import Panel
from arf_kernel.routing.state import RoutingStore

AUTHOR = Grant(Target("ollama", "primary"), "local", "primary-id", True)
TEAM = Grant(Target("vllm", "specialist"), "local2", "specialist-id", True)
LEFT = Grant(Target("claude", "sonnet"), "one", "pinned-sonnet-id", True)
RIGHT = Grant(Target("codex", "critic"), "two", "critic-id", True)
JUDGE = Grant(Target("ollama", "third-reviewer"), "local", "third-id", True)
QUOTE = 'Counted "7" rows\nand excluded 2.'


@dataclass
class Responder:
    grant: Grant
    respond: Callable[[WorkRequest], str]

    @property
    def binding(self) -> str:
        return self.grant.binding

    def __call__(self, request: WorkRequest) -> Outcome:
        request.check()
        return Outcome(self.respond(request), self.grant.expected_model, self.grant.target.host)


def command(r: WorkRequest, *args: str) -> None:
    ok, reply = r.call("arf_command", {"args": list(args)})
    assert ok, reply


@pytest.mark.parametrize(
    ("scenario", "expected", "votes"),
    [
        ("accepted", "verified", 2),
        ("no-signoff", "submitted", 2),
        ("declined", "returned", 2),
        ("split", "submitted", 2),
        ("adjudicated", "verified", 3),
        ("metadata", "submitted", 0),
        ("stale", "stale", 1),
    ],
)
def test_panel_before_canonical_signoff(tmp_path: Path, scenario: str, expected: str, votes: int) -> None:
    k = _study(tmp_path)
    key = c.add(k, c.USER, "Check the cohort selection")[0]
    (tmp_path / "result.md").write_text('Rows in "input"\n' + QUOTE + "\nThe final cohort has five rows.")
    grants = (AUTHOR, TEAM, LEFT, RIGHT, JUDGE)
    catalog = Catalog(grants)
    store = RoutingStore(tmp_path / ".arf" / "routes.db")
    panel = Panel(tmp_path / ".arf" / "panel.db")
    options = {
        "panel": True,
        **({"adjudicator": JUDGE.target.as_dict()} if scenario == "adjudicated" else {}),
    }
    data = {
        "mode": "hybrid",
        "specialist": TEAM.target.as_dict(),
        "verification": LEFT.target.as_dict(),
        "second_verifier": RIGHT.target.as_dict(),
        "automation": options,
    }
    preview = store.preview(
        data,
        expected=store.editor(AUTHOR.target, catalog)["revision"],
        primary=AUTHOR.target,
        catalog=catalog,
        context="study",
    )
    selection = store.confirm(
        preview["nonce"], consent=True, primary=AUTHOR.target, catalog=catalog, context="study"
    )
    study = Arf018Study(tmp_path, check=lambda: None)
    asked: list[Target] = []
    signed: list[str] = []

    def respond(r: WorkRequest) -> str:
        if r.role == c.LEAD:
            command(r, "todo", "start", key, "--stamp", row(k, key)["stamp"])
            command(
                r,
                "todo",
                "submit",
                key,
                "--stamp",
                row(k, key)["stamp"],
                "--output",
                "result.md",
                "--location",
                "private location",
                "--note",
                "private finding",
            )
            r.call("arf_assign_team", {"role": c.VERIFIER, "task": "Verify " + key})
            return "Consult the authoritative task list."
        if '"packet":' in r.prompt:
            assert not r.tools
            assert all(
                private not in r.prompt
                for private in ("private location", "private finding", "private lead request")
            )
            body = json.loads(r.prompt.splitlines()[-1])
            obj = json.loads(body["packet"])
            assert obj["task"] == key and QUOTE in obj["outputs"][0]["text"]
            if r.target == JUDGE.target:
                assert r.role == "adjudicator"
                assert [o["evidence"] for o in body["opinions"]] == [QUOTE, QUOTE]
            else:
                assert "opinions" not in body
            asked.append(r.target)
            reject = scenario == "declined" or (
                scenario in ("split", "adjudicated") and r.target == RIGHT.target
            )
            if scenario == "stale" and r.target == RIGHT.target:
                (tmp_path / "result.md").write_text("Replacement data")
            return json.dumps(
                {
                    "verdict": "return" if reject else "accept",
                    "reason": "Rechecked row counts and exclusions.",
                    "evidence": obj["objective"] if scenario == "metadata" else QUOTE,
                }
            )
        assert r.role == c.VERIFIER
        if scenario != "no-signoff":
            command(
                r,
                "todo",
                "verify",
                key,
                "--stamp",
                row(k, key)["stamp"],
                "--note",
                "Independently compared the cohort counts.",
            )
            signed.append(key)
        return "Native review finished."

    workers: dict[str, Worker] = {}
    for grant in grants:
        bind(workers, grant, Responder(grant, respond))
    engine = Engine(store, study, lambda: catalog, workers, panel=panel)
    if scenario in ("declined", "split", "metadata", "stale"):
        with pytest.raises(Hold):
            engine.run(selection, "private lead request")
    else:
        engine.run(selection, "private lead request")
    assert row(k, key)["status"] == expected
    assert signed == ([key] if expected == "verified" else [])
    records = panel.history(key)
    assert len(records) == votes
    assert (
        asked == [LEFT.target, RIGHT.target, JUDGE.target][: 1 if scenario == "metadata" else max(votes, 2)]
    )
    if records:
        assert records[0]["reported_model"] == LEFT.expected_model
    if scenario == "split":
        assert records[-1]["outcome"] == "disputed"
    elif scenario == "declined":
        assert records[-1]["outcome"] == "return"
        rulings = [r for r in store.history() if r["event"] == "panel"]
        assert rulings[-1]["verdict"] == "return" and rulings[-1]["task"] == key
        assert rulings[-1]["receipt"] in str(row(k, key)["history"])
    elif votes >= 2:
        assert records[-1]["outcome"] == "accept"
