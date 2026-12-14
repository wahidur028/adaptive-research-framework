"""Defects and dropped requirements found in the review of version 0.1.1. Each test was written before its fix."""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from test_guard import _bash, _hook
from test_kernel import BRIEF, _through, _write

from arf_kernel import guard, spec
from arf_kernel.cli import status
from arf_kernel.kernel import Kernel, KernelError

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]


def _arf(
    cwd: Path, *args: str, stdin: str = "", env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*ARF, *args], cwd=cwd, input=stdin, capture_output=True, text=True, check=False, env=env
    )


# ---- B1: a command is one transaction, also when several agents act at once -------------


def test_parallel_reservations_cannot_overcommit_and_get_distinct_ids(tmp_path: Path) -> None:
    _through(tmp_path, 3)  # budget limit 40
    results: list[str] = []
    gate = threading.Barrier(8)

    def reserve() -> None:
        k = Kernel.open(tmp_path)
        gate.wait()
        try:
            results.append(k.job_reserve("experiment-team", 10, "true", expect="it runs"))
        except KernelError:
            results.append("refused")

    threads = [threading.Thread(target=reserve) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    accepted = [r for r in results if r != "refused"]
    s = Kernel.open(tmp_path).state()
    assert len(accepted) == 4 and len(set(accepted)) == 4
    assert s.committed == 40 and len(s.jobs) == 4


# ---- B2: the latest verdict of a role decides ---------------------------------------------


def test_a_later_reject_withdraws_an_earlier_accept(tmp_path: Path) -> None:
    k = _through(tmp_path, 0)
    for kind in spec.STAGES[1]["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    k.review_submit(
        "evidence-verifier", k.review_request("research-lead", 1, "evidence-verifier"), "accept", "ok"
    )
    k.review_submit(
        "evidence-verifier",
        k.review_request("research-lead", 1, "evidence-verifier"),
        "reject",
        "source 2 is retracted",
    )
    with pytest.raises(KernelError, match="no 'accept' from evidence-verifier"):
        k.gate_pass("research-lead", 1)


# ---- B3: who may close a finding ------------------------------------------------------------


def test_a_finding_is_closed_by_its_author_or_the_adjudicator_only(tmp_path: Path) -> None:
    k = _through(tmp_path, 0)
    for kind in spec.STAGES[1]["artifacts"]:
        k.artifact_register("research-team", kind, _write(k.root, f"{kind}.md"))
    one = k.finding_open("evidence-verifier", 1, "major", "source 3 does not say this")
    two = k.finding_open("evidence-verifier", 1, "major", "the gap is already filled")
    with pytest.raises(KernelError, match="evidence-verifier.*or the adjudicator"):
        k.finding_resolve("research-lead", one, "looks fine to me")
    k.finding_resolve("evidence-verifier", one, "source replaced")
    k.finding_resolve("adjudicator", two, "ruled: scope expansion, not claim-critical")


# ---- B4, B5: the guard and wrapped or redirected shell commands ------------------------------


@pytest.mark.parametrize(
    "command",
    [
        'bash -c "arf confirm"',
        "sh -c 'arf budget 500 gpu-hours'",
        'script -qc "arf confirm" /dev/null',
        "arf close BLOCKED 'give up'",
    ],
)
def test_researcher_commands_are_refused_inside_a_wrapper(tmp_path: Path, command: str) -> None:
    _through(tmp_path, 0)
    assert _bash(tmp_path, command) == "deny"


@pytest.mark.parametrize(
    "command",
    ["cat > run.py <<'EOF'\nprint(1)\nEOF", "echo 'x=1' >> src/model.py", "printf 'a' | tee tools/fit.sh"],
)
def test_the_shell_cannot_create_a_code_file_before_the_design_gate(tmp_path: Path, command: str) -> None:
    k = _through(tmp_path, 2)
    assert _bash(tmp_path, command) == "deny"
    assert _bash(tmp_path, "echo notes > docs/notes.md") == "allow"
    from test_kernel import _complete

    _complete(k, 3)
    assert _bash(tmp_path, command) == "allow"


# ---- B6 to B10, B12: the command line ---------------------------------------------------------


def test_the_role_flag_is_accepted_anywhere_and_paths_are_relative_to_where_you_stand(tmp_path: Path) -> None:
    _through(tmp_path, 0)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "gap.md").write_text("gap", encoding="utf-8")
    out = _arf(tmp_path / "docs", "artifact", "gap-claim", "gap.md", "--as", "research-team")
    assert out.returncode == 0, out.stderr
    art = Kernel.open(tmp_path).state().artifacts["gap-claim"]
    assert (art["producer"], art["path"]) == ("research-team", os.path.join("docs", "gap.md"))
    assert _arf(tmp_path, "--as=research-team", "artifact", "problem-evidence", "docs/gap.md").returncode == 0


def test_a_missing_or_broken_brief_file_gives_a_plain_error(tmp_path: Path) -> None:
    _arf(tmp_path, "init", "demo")
    out = _arf(tmp_path, "brief", "propose", "nothing.json")
    assert out.returncode == 1 and out.stderr.startswith("arf: ") and "Traceback" not in out.stderr
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    out = _arf(tmp_path, "brief", "propose", "bad.json")
    assert out.returncode == 1 and out.stderr.startswith("arf: ") and "Traceback" not in out.stderr


def test_an_interrupted_job_can_be_settled_by_hand(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    job = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    k.job_dispatch("experiment-team", job)  # the run was started and then lost
    out = _arf(tmp_path, "job", "settle", job, "2", "--exit-code", "130")
    assert out.returncode == 0, out.stderr
    j = Kernel.open(tmp_path).state().jobs[job]
    assert (j["state"], j["actual"], j["exit_code"]) == ("settled", 2, 130)


def test_a_reservation_without_a_budget_says_what_to_do(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", {**BRIEF, "study_type": "review"})
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    from test_study_types import _complete

    for stage in (1, 2, 3):
        _complete(k, stage)
    with pytest.raises(KernelError, match="no budget is set"):
        k.job_reserve("experiment-team", 1, "true", expect="it runs")


def test_researcher_commands_check_before_they_ask_for_a_code(tmp_path: Path) -> None:
    from test_terminal import _on_terminal

    _arf(tmp_path, "init", "demo")
    code, seen = _on_terminal(tmp_path, ["confirm"], answer=None)
    assert code == 1 and "type" not in seen and "no brief" in seen
    code, seen = _on_terminal(tmp_path, ["decide", "C9", "accept"], answer=None)
    assert code == 1 and "type" not in seen


def test_decide_shows_the_request_and_its_impact_before_the_code(tmp_path: Path) -> None:
    from test_terminal import _on_terminal

    k = _through(tmp_path, 1)
    change = k.change_request("research-lead", "brief", "Add a noisy case at 10 dB")
    k.change_impact("research-lead", change, "Touches the claims and about 8 more gpu-hours")
    code, seen = _on_terminal(tmp_path, ["decide", change, "accept"], answer=None)
    assert code == 0
    assert seen.index("Add a noisy case at 10 dB") < seen.index("8 more gpu-hours") < seen.index("type ")


# ---- B11: an old Python must not lock up Claude Code -------------------------------------------


def test_on_an_old_python_the_hook_allows_outside_a_project_and_explains_inside(tmp_path: Path) -> None:
    env = {**os.environ, "ARF_PRETEND_OLD_PYTHON": "1"}
    outside = _arf(
        tmp_path,
        "guard",
        stdin=json.dumps({"cwd": str(tmp_path), "tool_name": "Bash", "tool_input": {"command": "ls"}}),
        env=env,
    )
    assert (outside.returncode, outside.stdout) == (0, "")
    (tmp_path / "p").mkdir()
    _arf(tmp_path / "p", "init", "demo")
    inside = _arf(
        tmp_path,
        "guard",
        stdin=json.dumps({"cwd": str(tmp_path / "p"), "tool_name": "Bash", "tool_input": {"command": "ls"}}),
        env=env,
    )
    out = json.loads(inside.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny" and "Python 3.11" in out["permissionDecisionReason"]
    plain = _arf(tmp_path, "status", env=env)
    assert plain.returncode == 1 and "Python 3.11" in plain.stderr


# ---- F1: a study with no resources to run ends in a reviewed blueprint ---------------------------


def test_a_blueprint_study_ends_after_a_reviewed_design_and_says_so(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", {**BRIEF, "study_type": "blueprint"})
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    from test_study_types import _complete

    for stage in range(1, len(spec.PROFILES["blueprint"])):
        _complete(k, stage)
    s = k.state()
    assert s.stage == len(s.stages) and s.budget_limit == 0 and "code" not in s.artifacts
    assert "blueprint" in s.artifacts
    assert status(k, s)["workflow"] == "BLUEPRINT_COMPLETE"


# ---- F2: workflow status, and an honest stop ------------------------------------------------------


def test_the_workflow_status_follows_the_project(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    assert status(k, k.state())["workflow"] == "INTERVIEWING"
    k.brief_propose("research-lead", BRIEF)
    assert status(k, k.state())["workflow"] == "AWAITING_SCOPE_CONFIRMATION"
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    assert status(k, k.state())["workflow"] == "WORKING"
    change = k.change_request("research-lead", "brief", "narrow the claim")
    k.change_impact("research-lead", change, "touches gate 1")
    assert status(k, k.state())["workflow"] == "WAITING_FOR_OWNER"
    k.change_decide(change, "dropped")
    k.pause()
    assert status(k, k.state())["workflow"] == "PAUSED"


def test_the_researcher_can_close_a_project_with_an_honest_outcome(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    with pytest.raises(KernelError, match="outcome"):
        k.close("WE_WON", "it is fine")
    with pytest.raises(KernelError):
        k.close("STOPPED_INCONCLUSIVE", " ")
    k.close("STOPPED_INCONCLUSIVE", "no claim survived the red team")
    s = k.state()
    assert status(k, s)["workflow"] == "STOPPED_INCONCLUSIVE"
    with pytest.raises(KernelError, match="closed"):
        k.artifact_register("research-team", "protocol", _write(k.root, "protocol.md"))
    assert guard.decide(_hook(tmp_path, "Write", file_path="notes.md"))[0] == "deny"
    assert _bash(tmp_path, "arf report") == "allow"
    k.resume()
    assert status(k, k.state())["workflow"] == "WORKING"


# ---- second review of the fixes themselves --------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        """python3 -c 'import pty; pty.spawn(["arf", "confirm"])'""",
        """python3 -c "import subprocess; subprocess.run(['arf','--as','x','budget','900','gpu-hours'])" """,
        "env X=1 arf --as=research-lead decide C1 accept",
        "arf --as a --as a --as a --as a --as a confirm",
    ],
)
def test_researcher_commands_are_refused_inside_program_text(tmp_path: Path, command: str) -> None:
    _through(tmp_path, 0)
    assert _bash(tmp_path, command) == "deny"


@pytest.mark.parametrize(
    "command", ["touch run.py", "cp notes.txt src/run.py", "mv draft.txt fit.sh", "sed -i s/a/b/ model.py"]
)
def test_file_commands_cannot_create_or_change_code_before_the_design_gate(
    tmp_path: Path, command: str
) -> None:
    k = _through(tmp_path, 2)
    assert _bash(tmp_path, command) == "deny"
    for harmless in (
        "cp notes.md docs/notes.md",
        "ls src/run.py",
        "git log --oneline 2>&1",
        "python3 --version > version.txt",
    ):
        assert _bash(tmp_path, harmless) == "allow", harmless
    from test_kernel import _complete

    _complete(k, 3)
    assert _bash(tmp_path, command) == "allow"


@pytest.mark.parametrize(
    "args", [["budget", "0", "gpu-hours"], ["overrule", "F9", "no"], ["resume"], ["instruct", " "]]
)
def test_a_researcher_command_that_cannot_succeed_never_asks_for_a_code(
    tmp_path: Path, args: list[str]
) -> None:
    from test_terminal import _on_terminal

    _arf(tmp_path, "init", "demo")
    code, seen = _on_terminal(tmp_path, args, answer=None)
    assert code == 1 and "type" not in seen and "arf:" in seen


def test_an_artifact_outside_the_project_is_refused_from_the_command_line(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    _through(project, 0)
    (tmp_path / "elsewhere.md").write_text("x", encoding="utf-8")
    out = _arf(project, "--as", "research-team", "artifact", "gap-claim", "../elsewhere.md")
    assert out.returncode == 1 and "inside the project" in out.stderr


def test_a_wrong_actual_cost_is_refused_before_the_job_starts(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    job = k.job_reserve("experiment-team", 5, "touch it-ran", expect="it runs")
    out = _arf(tmp_path, "job", "run", job, "--actual", "-5")
    assert out.returncode == 1 and not (tmp_path / "it-ran").exists()
    assert Kernel.open(tmp_path).state().jobs[job]["state"] == "reserved"
