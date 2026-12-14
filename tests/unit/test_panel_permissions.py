"""Regression checks for role enforcement and manuscript review on the existing ledger."""

import json
from pathlib import Path

import pytest
from test_kernel import BRIEF, _complete, _through, _write
from test_web import _app, _get, _post, _study

from arf_kernel import cli, guard, panel, permissions, spec
from arf_kernel.codex_tools import StudyTools, tools
from arf_kernel.kernel import Kernel, KernelError

LEAD = permissions.LEAD
WRITER = "writing-team"


def _paper(root: Path, mode: str = "conference") -> Kernel:
    k = _through(root, 6)
    for kind in ("manuscript", "report"):
        k.artifact_register(WRITER, kind, _write(root, kind + ".md"))
    k.panel_mode_set(mode, "Example venue")
    return k


def _submit(k: Kernel, role: str, phase: str, verdict: str = "accept", rid: str = "P1") -> None:
    k.panel_action(
        role, phase, round_id=rid, verdict=verdict, note="Specific opinion " + role, evidence="Table 2, run 4"
    )


def _round(k: Kernel) -> None:
    for role in panel.REVIEWERS:
        _submit(k, role, "review")
    _submit(k, WRITER, "respond")
    for role in panel.REVIEWERS:
        _submit(k, role, "recheck")


@pytest.mark.parametrize(("mode", "chair"), list(spec.PANEL_CHAIRS.items()))
def test_round_enforces_order_and_remembers_dissent(tmp_path: Path, mode: str, chair: str) -> None:
    k = _paper(tmp_path, mode)
    before = k.state().gates
    with pytest.raises(KernelError):
        k.review_request(LEAD, 7, "contribution-panel")
    with pytest.raises(KernelError):
        k.panel_action(WRITER, "open")
    assert k.panel_action(LEAD, "open") == "P1"
    with pytest.raises(KernelError):
        k.panel_action(LEAD, "open")
    with pytest.raises(KernelError):
        k.gate_pass(LEAD, 7)
    first, second, third = panel.REVIEWERS
    _submit(k, first, "review", "reject")
    assert "Specific opinion" not in json.dumps(panel.visible(k.state()))
    assert "Specific opinion" not in cli.report(k, k.state())
    for role, step in [
        (first, "review"),
        (LEAD, "review"),
        (WRITER, "respond"),
        (first, "recheck"),
        (chair, "decide"),
    ]:
        with pytest.raises(KernelError):
            _submit(k, role, step)
    _submit(k, second, "review")
    _submit(k, third, "review")
    assert "Specific opinion" in cli.report(k, k.state())
    k = Kernel.open(tmp_path)
    _submit(k, WRITER, "respond")
    with pytest.raises(KernelError):
        _submit(k, WRITER, "respond")
    _submit(k, first, "recheck", "reject")
    assert panel.visible(k.state())[0]["rechecks"][first] == {"sealed": True}
    with pytest.raises(KernelError):
        _submit(k, chair, "decide", "ready")
    _submit(k, second, "recheck")
    _submit(k, third, "recheck")
    wrong = "area-chair" if mode == "journal" else "handling-editor"
    f = k.finding_open(second, 7, "major", "Missing evidence")
    for role in (LEAD, wrong, first):
        with pytest.raises(KernelError):
            k.finding_resolve(role, f, "Invalid closure")
    with pytest.raises(KernelError):
        _submit(k, chair, "decide", "ready")
    k.finding_resolve(chair, f, "The appendix contains the missing evidence.")
    with pytest.raises(KernelError):
        _submit(k, wrong, "decide", "ready")
    _submit(k, chair, "decide", "ready")
    with pytest.raises(KernelError):
        _submit(k, chair, "decide", "ready")
    with pytest.raises(KernelError):
        k.gate_pass(second, 7)
    k.gate_pass(LEAD, 7)
    s = Kernel.open(tmp_path).state()
    assert all(k.gate_is_current(s, n) for n in range(8))
    assert s.rounds[0]["rechecks"][first]["verdict"] == "reject"
    assert s.rounds[0]["decision"]["by"] == chair
    assert k.store.verify().ok
    k.panel_mode_set("standard", "")
    assert k.state().gates == s.gates and not k.gate_is_current(k.state(), 7)
    assert all(k.gate_is_current(k.state(), n) for n in before)
    ticket = k.review_request(LEAD, 7, "contribution-panel")
    k.review_submit("contribution-panel", ticket, "accept", "Checked")
    k.gate_pass(LEAD, 7)
    assert len(k.state().rounds) == 1


@pytest.mark.parametrize("decision", ["revise", "reject"])
def test_adverse_decision_requires_a_new_packet(tmp_path: Path, decision: str) -> None:
    k = _paper(tmp_path)
    k.panel_action(LEAD, "open")
    _round(k)
    _submit(k, "area-chair", "decide", decision)
    with pytest.raises(KernelError):
        k.gate_pass(LEAD, 7)
    with pytest.raises(KernelError):
        k.panel_action(LEAD, "open")
    k.artifact_register(WRITER, "manuscript", _write(tmp_path, "revised.md", "revised"))
    assert k.panel_action(LEAD, "open") == "P2"
    with pytest.raises(KernelError):
        _submit(k, panel.REVIEWERS[0], "review")
    assert not k.state().rounds[-1]["reviews"]
    assert k.state().rounds[0]["decision"]["verdict"] == decision


@pytest.mark.parametrize("change", ["manuscript", "results", "supplement", "registered", "venue"])
def test_changed_inputs_cannot_keep_a_ready_decision(tmp_path: Path, change: str) -> None:
    k = _paper(tmp_path)
    k.job_reserve("experiment-team", 1, "python train.py", "a score")
    k.panel_action(LEAD, "open", attachments=[_write(tmp_path, "supplement.md")])
    _round(k)
    _submit(k, "area-chair", "decide", "ready")
    k.gate_pass(LEAD, 7)
    if change == "registered":
        k.artifact_register("experiment-team", "results", _write(tmp_path, "new-results.md", "new results"))
    elif change == "venue":
        k.panel_mode_set("conference", "A different track")
    else:
        _write(tmp_path, change + ".md", "new bytes")
    s = k.state()
    assert not k.gate_is_current(s, 7)
    assert cli.status(k, s)["panel"]["current"] is None
    assert cli.status(k, s)["workflow"] != "COMPLETED"


def test_standard_ticket_protects_draft_and_evidence(tmp_path: Path) -> None:
    k = _through(tmp_path, 7)
    assert k.state().panel_mode == "standard"
    ticket = k.review_request(LEAD, 7, "contribution-panel")
    _write(tmp_path, "manuscript.md", "changed")
    assert not k.gate_is_current(k.state(), 7)
    with pytest.raises(KernelError):
        k.review_submit("contribution-panel", ticket, "accept", "OK")
    _write(tmp_path, "manuscript.md", "manuscript")
    assert k.gate_is_current(k.state(), 7)
    k.artifact_register("experiment-team", "results", _write(tmp_path, "new-results.md", "different"))
    assert not k.gate_is_current(k.state(), 7)
    with pytest.raises(KernelError):
        k.review_submit("contribution-panel", ticket, "accept", "OK")


def test_only_manuscript_studies_can_opt_in(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "Plan only")
    k.brief_propose(LEAD, {**BRIEF, "study_type": "blueprint"})
    k.brief_confirm(1)
    with pytest.raises(KernelError):
        k.panel_mode_set("journal", "journal")
    assert k.state().stages[-1]["accept"] == ["contribution-panel"]


def test_web_preview_is_read_only_and_partial_reports_stay_hidden(tmp_path: Path) -> None:
    k = _study(tmp_path, 7)
    app, headers = _app()
    decision = dict(
        path=str(tmp_path), action="panel-mode", fields={"mode": "journal", "venue": "Target journal"}
    )
    before = k.store.head()
    preview = _post(app, headers, "/api/preview", decision)
    assert "Target journal" in preview["show"] and before == k.store.head()
    _post(app, headers, "/api/commit", {"nonce": preview["nonce"]})
    assert k.state().panel_mode == "journal" and not k.gate_is_current(k.state(), 7)
    k.panel_action(LEAD, "open")
    _submit(k, "methods-reviewer", "review")
    detail = _get(app, headers, f"/api/study?path={tmp_path}")
    assert detail["panel"]["chair"] == "handling-editor"
    assert "Specific opinion" not in json.dumps(detail)


@pytest.mark.parametrize("role", sorted(permissions.REVIEWERS))
def test_reviewers_cannot_write_run_delegate_or_override_roles(tmp_path: Path, role: str) -> None:
    k = _through(tmp_path, 0)
    broker = StudyTools(tmp_path, role, lambda *_: (True, "delegated"))
    assert {t["name"] for t in tools(role)} == {"arf_command", "arf_read_file", "arf_list_files"}
    assert not broker.call("arf_assign_team", {"role": WRITER, "task": "write"})[0]
    assert not broker.call("arf_write_file", {"path": "study.md", "text": "replacement"})[0]
    assert not (tmp_path / "study.md").exists()
    for args in (
        ["artifact", "report", "study.md"],
        ["job", "reserve", "1"],
        ["--as", LEAD, "gate", "1"],
        ["gate", "1", "--as=" + LEAD],
        ["--as", role, "status", "--as", role],
        ["panel-mode", "standard"],
    ):
        assert not broker.call("arf_command", {"args": args})[0]
    with pytest.raises(KernelError):
        k.artifact_register(role, "report", _write(tmp_path, "draft.md"))
    hook = {"cwd": str(tmp_path), "agent_type": "arf:" + role, "agent_id": "r1"}
    for tool, fields in (
        ("Write", {"file_path": "paper.md"}),
        ("Agent", {}),
        ("Bash", {"command": "arf gate 1"}),
        ("Bash", {"command": "arf --as research-lead status"}),
        ("Read", {"file_path": ".arf/record.db"}),
    ):
        assert guard.decide(dict(hook, tool_name=tool, tool_input=fields))[0] == "deny"
    assert guard.decide(dict(hook, tool_name="Bash", tool_input={"command": "arf panel show"})) == guard.ALLOW


def test_managed_role_binding_and_positive_producer_path(tmp_path: Path) -> None:
    k = _paper(tmp_path)
    hook = {
        "cwd": str(tmp_path),
        "session_id": "s1",
        "tool_name": "Bash",
        "tool_input": {"command": "arf --as methods-reviewer panel show"},
    }
    assert guard.decide(hook)[0] == "deny"
    assert guard.decide(dict(hook, agent_id="unknown"))[0] == "deny"
    assert guard.decide(dict(hook, agent_type="arf:methods-reviewer")) == guard.ALLOW
    producer = StudyTools(tmp_path, WRITER)
    assert producer.call("arf_write_file", {"path": "draft.md", "text": "A draft"})[0]
    assert not producer.call("arf_write_file", {"path": "researcher-files/input.md", "text": "overwrite"})[0]
    assert not producer.call("arf_write_file", {"path": "../outside.md", "text": "overwrite"})[0]
    with pytest.raises(KernelError):
        k.job_reserve(WRITER, 1, "python train.py", "a score")
    assert StudyTools(tmp_path, LEAD).call("arf_command", {"args": ["panel", "open"]})[0]
    for phase in ("review", "recheck"):
        for role in panel.REVIEWERS:
            ok, message = StudyTools(tmp_path, role).call(
                "arf_command",
                {
                    "args": [
                        "panel",
                        phase,
                        "P1",
                        "accept",
                        "Verified $x$ in `A`.\nA second line with punctuation; evidence follows.",
                        "--evidence",
                        "Appendix 2",
                    ]
                },
            )
            assert ok, message
        if phase == "review":
            assert producer.call("arf_command", {"args": ["panel", "respond", "P1", "See appendix 2"]})[0]
    assert StudyTools(tmp_path, "area-chair").call(
        "arf_command", {"args": ["panel", "decide", "P1", "ready", "Agreement", "--evidence", "Appendix 2"]}
    )[0]
    assert k.gate_blockers(k.state(), 7) == []


@pytest.mark.parametrize(
    ("kind", "mode"),
    [
        ("theory", "NONEMPIRICAL_EXECUTION"),
        ("review", "NONEMPIRICAL_EXECUTION"),
        ("qualitative", "NONEMPIRICAL_EXECUTION"),
        ("exploratory", "FULL_EXECUTION"),
        ("experiment", "LIMITED_EXECUTION"),
    ],
)
def test_other_manuscript_profiles_follow_their_own_stages(tmp_path: Path, kind: str, mode: str) -> None:
    k = Kernel.create(tmp_path, "Manuscript")
    k.brief_propose(LEAD, {**BRIEF, "study_type": kind, "execution_mode": mode})
    k.brief_confirm(1)
    k.panel_mode_set("journal", "Example")
    final = len(k.state().stages) - 1
    with pytest.raises(KernelError):
        k.panel_action(LEAD, "open")
    for stage in range(final):
        _complete(k, stage)
    for artifact in k.state().stages[final]["artifacts"]:
        k.artifact_register(WRITER, artifact, _write(tmp_path, artifact + ".md", artifact))
    k.panel_action(LEAD, "open")
    _round(k)
    _submit(k, "handling-editor", "decide", "ready")
    k.gate_pass(LEAD, final)
    assert cli.status(k, k.state())["workflow"] == "COMPLETED"


def test_protected_files_and_paused_panel(tmp_path: Path) -> None:
    k = _paper(tmp_path)
    role = "methods-reviewer"
    broker = StudyTools(tmp_path, role)
    assert not broker.call("arf_read_file", {"path": ".arf/record.db"})[0]
    assert not broker.call("arf_command", {"args": ["stats", "../data.json"]})[0]
    assert not broker.call("arf_command", {"args": ["skills", "show", "some-skill", "--required", "reason"]})[
        0
    ]
    with pytest.raises(KernelError):
        k.panel_action(LEAD, "open", attachments=[".arf/record.db"])
    k.panel_action(LEAD, "open")
    k.pause()
    assert broker.call("arf_command", {"args": ["panel", "show"]})[0]
    with pytest.raises(KernelError):
        _submit(k, role, "review")
    k.resume()
    _submit(k, role, "review")
    assert role in k.state().rounds[0]["reviews"]
