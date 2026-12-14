"""The kernel's rules: who may do what, and what a gate needs."""

import json
from pathlib import Path

import pytest

from arf_kernel import claims, exposure, spec
from arf_kernel.kernel import Kernel, KernelError

BRIEF = {"goal": "Test whether algorithm G needs fewer measurements than OMP", "budget": "40 gpu-hours"}


def _write(root: Path, name: str, text: str = "x") -> str:
    if name.startswith("exposure-score"):  # this kind is checked: it must be a valid exposure record
        record = exposure.template()
        record["claim"] = text
        text = json.dumps(record)
    for kind in ("claim-audit", "claims", "protocol"):  # these kinds are checked too: start from the template
        if name.startswith(kind):
            text = claims.template(kind) + f"\n<!-- {text} -->\n"
            break
    (root / name).write_text(text, encoding="utf-8")
    return name


def _start(tmp_path: Path) -> Kernel:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    return k


def _complete(k: Kernel, stage: int, producer: str = "research-team", tag: str = "") -> None:
    """Register every artifact of a stage, collect every review, pass the gate."""
    rule = k.state().stages[
        stage
    ]  # the rules of this record: since 0.4 an experiment ends with a claim audit
    for kind in rule["artifacts"]:
        k.artifact_register(producer, kind, _write(k.root, f"{kind}{tag}.md", f"{kind}{tag}"))
    if rule.get("needs_budget") and k.state().budget_limit == 0:
        k.budget_set(40, "gpu-hours")
        k.runs_set("auto")  # these tests are not about the researcher's yes to each run
    for role in rule["report"]:
        k.review_submit(role, k.review_request("research-lead", stage, role), "report", "see findings")
    for role in rule["accept"]:
        k.review_submit(role, k.review_request("research-lead", stage, role), "accept", "ok")
    k.gate_pass("research-lead", stage)


def _through(tmp_path: Path, last: int) -> Kernel:
    k = _start(tmp_path)
    for stage in range(1, last + 1):
        _complete(k, stage)
    return k


def test_a_whole_project_can_run_from_brief_to_the_last_gate(tmp_path: Path) -> None:
    k = _through(tmp_path, 7)
    s = k.state()
    assert s.stage == len(spec.STAGES)
    assert all(k.gate_is_current(s, n) for n in range(len(spec.STAGES)))
    assert k.store.verify()


def test_the_state_is_a_function_of_the_record(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    assert Kernel.open(tmp_path).state() == k.state()


# ---- authority -----------------------------------------------------------------


def test_an_agent_cannot_issue_a_researcher_command(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    for kind in ("brief.confirm", "budget.set", "change.decide", "project.pause", "finding.overrule"):
        with pytest.raises(KernelError, match="needs the authority 'user'"):
            k._emit(kind, "agent", "research-lead", {})
    assert not k.state().brief_confirmed


def test_stage_zero_needs_the_researchers_confirmation(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    with pytest.raises(KernelError, match="has not confirmed"):
        k.gate_pass("research-lead", 0)


def test_only_the_current_brief_can_be_confirmed(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    k.brief_propose("research-lead", {**BRIEF, "venue": "IEEE TSP"})
    with pytest.raises(KernelError):
        k.brief_confirm(1)
    k.brief_confirm(2)


# ---- review and findings ---------------------------------------------------------


def test_a_gate_lists_everything_that_is_missing(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    blockers = k.gate_blockers(k.state(), 2)
    assert "artifact missing: claims" in blockers
    assert "no 'accept' from adjudicator on the current stage package" in blockers
    assert "no report from red-team on the current stage package" in blockers
    assert "no report from devils-advocate on the current stage package" in blockers


def test_the_idea_gate_needs_red_team_devils_advocate_and_adjudicator(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    for kind in spec.STAGES[2]["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    k.review_submit("adjudicator", k.review_request("research-lead", 2, "adjudicator"), "accept", "ok")
    with pytest.raises(KernelError, match="no report from red-team"):
        k.gate_pass("research-lead", 2)


def test_a_producer_cannot_review_its_own_package(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    for kind in spec.STAGES[2]["artifacts"]:
        path = _write(k.root, f"{kind}.md")
        with pytest.raises(KernelError, match="Review roles"):
            k.artifact_register("adjudicator", kind, path)
        # A pre-0.10 ledger can still name a reviewer as a past producer.
        k.artifact_register("research-team", kind, path)
        k.store.append({**list(k.store.events())[-1].body, "actor": "adjudicator"})
    ticket = k.review_request("research-lead", 2, "adjudicator")
    with pytest.raises(KernelError, match="cannot review it"):
        k.review_submit("adjudicator", ticket, "accept", "my own work is fine")


def test_a_ticket_belongs_to_its_role(tmp_path: Path) -> None:
    k = _start(tmp_path)
    for kind in spec.STAGES[1]["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    ticket = k.review_request("research-lead", 1, "evidence-verifier")
    with pytest.raises(KernelError, match="is for 'evidence-verifier'"):
        k.review_submit("research-team", ticket, "accept", "fine")


def test_a_review_goes_stale_when_the_package_changes(tmp_path: Path) -> None:
    k = _start(tmp_path)
    for kind in spec.STAGES[1]["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    ticket = k.review_request("research-lead", 1, "evidence-verifier")
    k.artifact_register("research-team", "gap-claim", _write(k.root, "gap-claim.md", "a different claim"))
    with pytest.raises(KernelError, match="package changed"):
        k.review_submit("evidence-verifier", ticket, "accept", "ok")


def test_an_open_major_finding_blocks_the_gate_and_a_minor_one_does_not(tmp_path: Path) -> None:
    k = _start(tmp_path)
    rule = spec.STAGES[1]
    for kind in rule["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    k.review_submit(
        "evidence-verifier", k.review_request("research-lead", 1, "evidence-verifier"), "accept", "ok"
    )
    k.finding_open("evidence-verifier", 1, "minor", "typo in a citation")
    major = k.finding_open("evidence-verifier", 1, "major", "source 3 does not say this")
    with pytest.raises(KernelError, match="open major finding"):
        k.gate_pass("research-lead", 1)
    with pytest.raises(KernelError, match="cannot close it"):
        k.finding_resolve("research-team", major, "we think it is fine")
    k.finding_resolve("evidence-verifier", major, "source replaced and checked")
    k.gate_pass("research-lead", 1)


def test_the_researcher_can_overrule_a_finding_with_a_reason(tmp_path: Path) -> None:
    k = _start(tmp_path)
    finding = k.finding_open("red-team", 1, "critical", "the problem is not real")
    with pytest.raises(KernelError):
        k.finding_overrule(finding, "  ")
    k.finding_overrule(finding, "I have field evidence that it is")
    f = k.state().findings[finding]
    assert (f["status"], f["closed_by"]) == ("overruled", "researcher")


# ---- stale gates -----------------------------------------------------------------


def test_a_new_brief_makes_every_gate_stale_until_it_is_passed_again(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    k.brief_propose("research-lead", {**BRIEF, "goal": "Also test at 10 dB noise"})
    s = k.state()
    assert not any(k.gate_is_current(s, n) for n in range(3))
    with pytest.raises(KernelError, match="has not confirmed"):
        k.gate_pass("research-lead", 0)
    k.brief_confirm(2)
    k.gate_pass("research-lead", 0)
    with pytest.raises(KernelError, match="no 'accept' from evidence-verifier"):
        k.gate_pass("research-lead", 1)  # the old review was of the old package


def test_a_changed_artifact_makes_its_gate_stale_and_blocks_later_gates(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    k.artifact_register("research-team", "gap-claim", _write(k.root, "gap-claim.md", "narrower claim"))
    s = k.state()
    assert not k.gate_is_current(s, 1) and k.gate_is_current(s, 2)
    assert "the gate of stage 1 is not current" in k.gate_blockers(s, 3)


def test_an_artifact_cannot_be_registered_ahead_of_its_stage(tmp_path: Path) -> None:
    k = _start(tmp_path)
    with pytest.raises(KernelError, match="belongs to stage 4"):
        k.artifact_register("coding-team", "code", _write(k.root, "main.py"))
    with pytest.raises(KernelError, match="no such file inside the project"):
        k.artifact_register("research-team", "gap-claim", "../outside.md")


def test_a_changed_analysis_after_the_freeze_needs_fresh_confirmation(tmp_path: Path) -> None:
    k = _through(tmp_path, 6)
    k.artifact_register(
        "experiment-team", "analysis-freeze", _write(k.root, "analysis-freeze.md", "new analysis")
    )
    s = k.state()
    assert "confirmation-result" not in s.artifacts
    assert "artifact missing: confirmation-result" in k.gate_blockers(s, 6)


# ---- budget and jobs ---------------------------------------------------------------


def test_no_job_before_the_design_gate(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    with pytest.raises(KernelError, match="no job before the design gate"):
        k.job_reserve("experiment-team", 1, "true", expect="it runs")


def test_the_budget_is_never_over_committed(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    a = k.job_reserve("experiment-team", 30, "true", expect="it runs")
    with pytest.raises(KernelError, match="over budget"):
        k.job_reserve("experiment-team", 11, "true", expect="it runs")
    for bad in (-5, True, "3"):  # 0 is a setup step since rules 0.4
        with pytest.raises(KernelError):
            k.job_reserve("experiment-team", bad, "true", expect="it runs")  # type: ignore[arg-type]
    k.job_dispatch("experiment-team", a)
    k.job_settle("experiment-team", a, 12, 0)
    assert k.state().committed == 12
    k.job_reserve("experiment-team", 28, "true", expect="it runs")
    with pytest.raises(KernelError, match="cannot go below"):
        k.budget_set(39, "gpu-hours")


def test_a_job_starts_at_most_once_and_only_under_the_approved_context(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    a, b = (
        k.job_reserve("experiment-team", 5, "true", expect="it runs"),
        k.job_reserve("experiment-team", 5, "true", expect="it runs"),
    )
    k.job_dispatch("experiment-team", a)
    with pytest.raises(KernelError, match="at most once"):
        k.job_dispatch("experiment-team", a)
    k.artifact_register("architecture-team", "protocol", _write(k.root, "protocol.md", "changed protocol"))
    with pytest.raises(KernelError, match="changed after this job was reserved"):
        k.job_dispatch("experiment-team", b)


def test_an_overrun_is_recorded(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    a = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    k.job_dispatch("experiment-team", a)
    k.job_settle("experiment-team", a, 9, 0)
    assert [e.body["data"]["overrun"] for e in k.store.events() if e.body["type"] == "job.settle"] == [True]


# ---- the researcher in the loop ------------------------------------------------------


def test_a_change_needs_an_impact_note_before_it_can_be_accepted(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    change = k.change_request("research-lead", "brief", "Add a noisy case at 10 dB")
    with pytest.raises(KernelError, match="no impact note"):
        k.change_decide(change, "accepted")
    k.change_impact("research-lead", change, "Touches the claims, gate 2 and about 8 more gpu-hours")
    k.change_decide(change, "accepted")
    assert k.state().changes[change]["status"] == "accepted"


def test_a_pause_stops_agent_commands_but_not_change_requests(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    k.pause()
    with pytest.raises(KernelError, match="paused"):
        k.artifact_register("research-team", "claims", _write(k.root, "claims.md"))
    with pytest.raises(KernelError, match="paused"):
        k.gate_pass("research-lead", 2)
    k.change_request("research-lead", "ask", "Why is the project paused?")
    k.resume()
    k.artifact_register("research-team", "claims", _write(k.root, "claims.md"))


def test_instructions_from_the_researcher_are_kept_in_order(tmp_path: Path) -> None:
    k = _start(tmp_path)
    k.instruction_add("Use 500 trials, not 200")
    k.instruction_add("Report medians as well")
    assert k.state().instructions == ["Use 500 trials, not 200", "Report medians as well"]


def test_a_damaged_record_stops_every_command(tmp_path: Path) -> None:
    import sqlite3

    k = _through(tmp_path, 1)
    db = sqlite3.connect(tmp_path / ".arf" / "record.db", isolation_level=None)
    db.execute("DROP TRIGGER events_no_delete")
    db.execute("DELETE FROM events WHERE seq = 3")
    with pytest.raises(KernelError, match="fails verification"):
        k.gate_pass("research-lead", 2)
