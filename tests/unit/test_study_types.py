"""Study types: an experiment and a literature review do not need the same evidence.

Found at first use on Claude Code, 29 Nov 2026: the owner's first project was a review article with
no compute, and the only stage machine asked for code, a baseline and a confirmation run.
"""

from pathlib import Path

import pytest
from test_kernel import BRIEF, _write

from arf_kernel import spec
from arf_kernel.kernel import Kernel, KernelError

REVIEW = {**BRIEF, "study_type": "review"}


def _start(tmp_path: Path, brief: dict[str, str]) -> Kernel:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", brief)
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    return k


def _complete(k: Kernel, stage: int) -> None:
    rule = k.state().stages[stage]
    for kind in rule["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md", kind))
    for role in rule["report"]:
        k.review_submit(role, k.review_request("research-lead", stage, role), "report", "see findings")
    for role in rule["accept"]:
        k.review_submit(role, k.review_request("research-lead", stage, role), "accept", "ok")
    k.gate_pass("research-lead", stage)


@pytest.mark.parametrize("study", sorted(spec.PROFILES))
def test_every_study_type_can_run_from_the_brief_to_its_last_gate(tmp_path: Path, study: str) -> None:
    """The check that would have caught the 0.1.0 mistake: no kind of project may be unable to finish."""
    k = _start(tmp_path, {**BRIEF, "study_type": study})
    for stage in range(1, len(spec.PROFILES[study])):
        if k.state().stages[stage].get("needs_budget"):
            k.budget_set(40, "gpu-hours")
            k.runs_set("auto")
        _complete(k, stage)
    s = k.state()
    assert s.stage == len(s.stages) and all(k.gate_is_current(s, n) for n in range(len(s.stages)))


def test_a_brief_without_a_study_type_is_an_experiment(tmp_path: Path) -> None:
    k = _start(tmp_path, BRIEF)
    assert k.state().stages == spec.stages_for({})
    assert [st["name"] for st in k.state().stages] == [st["name"] for st in spec.STAGES]


def test_an_unknown_study_type_is_refused(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    with pytest.raises(KernelError, match="study_type"):
        k.brief_propose("research-lead", {**BRIEF, "study_type": "vibes"})


def test_a_review_runs_to_the_last_gate_without_code_budget_or_a_confirmation_run(tmp_path: Path) -> None:
    k = _start(tmp_path, REVIEW)
    for stage in range(1, 8):
        _complete(k, stage)
    s = k.state()
    assert s.stage == 8 and s.budget_limit == 0 and not s.jobs
    assert {"evidence-table", "claim-audit"} <= set(s.artifacts)
    assert not {"code", "baseline-check", "confirmation-result"} & set(s.artifacts)


def test_a_review_still_needs_the_idea_attacked_and_the_protocol_reviewed(tmp_path: Path) -> None:
    k = _start(tmp_path, REVIEW)
    _complete(k, 1)
    s = k.state()
    assert "no report from red-team on the current stage package" in k.gate_blockers(s, 2)
    assert "no report from devils-advocate on the current stage package" in k.gate_blockers(s, 2)
    assert "no 'accept' from design-reviewer on the current stage package" in k.gate_blockers(s, 3)
    assert not any("budget" in b for b in k.gate_blockers(s, 3))


def test_a_review_has_no_code_artifact_and_says_what_it_has_instead(tmp_path: Path) -> None:
    k = _start(tmp_path, REVIEW)
    for stage in range(1, 4):
        _complete(k, stage)
    with pytest.raises(KernelError, match="unknown artifact kind 'code'.*evidence-table"):
        k.artifact_register("coding-team", "code", _write(k.root, "main.py"))


def test_every_claim_in_a_review_is_audited_by_the_evidence_verifier(tmp_path: Path) -> None:
    rule = spec.PROFILES["review"][6]
    assert rule["artifacts"] == ["claim-audit"] and rule["accept"] == ["evidence-verifier"]
    assert spec.PROFILES["review"][4]["accept"] == ["evidence-verifier"]


def test_changing_the_study_type_is_a_brief_change_that_makes_gates_stale(tmp_path: Path) -> None:
    k = _start(tmp_path, BRIEF)
    _complete(k, 1)
    k.brief_propose("research-lead", REVIEW)
    s = k.state()
    assert s.stages == spec.PROFILES["review"]
    assert not k.gate_is_current(s, 0) and not k.gate_is_current(s, 1)
    assert "the researcher has not confirmed the current brief (they run: arf confirm)" in k.gate_blockers(
        s, 0
    )


def test_every_study_type_keeps_the_reviews_before_the_work(tmp_path: Path) -> None:
    assert {name: len(stages) for name, stages in spec.PROFILES.items()} == {
        "experiment": 8,
        "exploratory": 8,
        "review": 8,
        "theory": 8,
        "qualitative": 8,
        "blueprint": 5,
    }
    for name, stages in spec.PROFILES.items():
        assert [st["id"] for st in stages] == list(range(len(stages))), name
        assert stages[2]["report"] == ["red-team", "devils-advocate"] and stages[2]["accept"] == [
            "adjudicator"
        ], name
        assert stages[3]["accept"] == ["design-reviewer"], name
        kinds = [k for st in stages for k in st["artifacts"]]
        assert len(kinds) == len(set(kinds)), f"{name}: an artifact kind belongs to one stage"
