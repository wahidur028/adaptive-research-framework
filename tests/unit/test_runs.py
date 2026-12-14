"""Runs that the researcher allows (owner decision of 1 Dec 2026).

The team says what it will run and what it expects. The researcher allows it. The kernel starts it
in the background and keeps the output. Written before the code.
"""

import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from test_guard import _bash
from test_kernel import _through
from test_web import _app as _page
from test_web import _get, _post

from arf_kernel import home
from arf_kernel.cli import status
from arf_kernel.kernel import Kernel, KernelError

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]


def _arf(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*ARF, *args], cwd=cwd, capture_output=True, text=True, check=False, timeout=60)


def _study(tmp_path: Path) -> Kernel:
    k = _through(tmp_path, 3)  # the helper lets runs start without asking; these tests want the default
    k.runs_set("ask")
    return k


def _wait_settled(root: Path, job: str) -> dict[str, Any]:
    end = time.time() + 30
    while time.time() < end:
        j = Kernel.open(root).state().jobs[job]
        if j["state"] == "settled":
            return j
        time.sleep(0.1)
    raise AssertionError(f"{job} never finished: {Kernel.open(root).state().jobs[job]}")


def test_a_run_says_what_it_expects_before_it_is_reserved(tmp_path: Path) -> None:
    k = _study(tmp_path)
    with pytest.raises(KernelError, match="expect"):
        k.job_reserve("experiment-team", 5, "python train.py")
    with pytest.raises(KernelError, match="E09"):
        k.job_reserve("experiment-team", 5, "python train.py", expect="loss goes down", experiment="E09")
    job = k.job_reserve(
        "experiment-team", 5, "python train.py", expect="G beats OMP below 70 measurements", experiment="E01"
    )
    assert k.state().jobs[job]["expect"] == "G beats OMP below 70 measurements"
    setup = k.job_reserve(
        "coding-team", 0, "pip install numpy", expect="the package installs"
    )  # a setup step costs nothing
    assert k.state().jobs[setup]["amount"] == 0


def test_a_run_waits_for_the_researcher_and_starts_only_after_the_yes(tmp_path: Path) -> None:
    k = _study(tmp_path)
    job = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    with pytest.raises(KernelError, match="waits for the researcher"):
        k.job_dispatch("experiment-team", job)
    st = status(k, k.state())
    assert any(f"arf allow {job}" in w for w in st["waiting_for_researcher"])
    k.job_allow(job)
    assert k.job_dispatch("experiment-team", job) == "true"
    with pytest.raises(KernelError):
        k.job_allow(job)  # a yes is for a run that has not started


def test_the_researcher_can_let_runs_start_without_asking_inside_the_budget(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.runs_set("auto")
    job = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    k.job_dispatch("experiment-team", job)
    with pytest.raises(KernelError, match="over budget"):
        k.job_reserve("experiment-team", 99, "true", expect="too much")  # the budget still holds
    with pytest.raises(KernelError):
        k.runs_set("sometimes")


def test_a_changed_plan_takes_the_yes_away(tmp_path: Path) -> None:
    k = _study(tmp_path)
    job = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    k.job_allow(job)
    k.brief_propose("research-lead", {**k.state().brief, "goal": "a different goal"})
    k.brief_confirm(2)
    with pytest.raises(KernelError):
        k.job_dispatch("experiment-team", job)


def test_the_agent_cannot_allow_its_own_run(tmp_path: Path) -> None:
    k = _study(tmp_path)
    job = k.job_reserve("experiment-team", 5, "true", expect="it runs")
    for command in (f"arf allow {job}", "arf allow all", "arf runs auto", f"bash -c 'arf allow {job}'"):
        assert _bash(tmp_path, command) == "deny", command
    out = _arf(tmp_path, "allow", job)
    assert out.returncode == 1 and Kernel.open(tmp_path).state().jobs[job].get("allowed") is not True


def test_a_run_starts_in_the_background_keeps_its_output_and_settles_itself(tmp_path: Path) -> None:
    k = _study(tmp_path)
    out = _arf(
        tmp_path,
        "--as",
        "experiment-team",
        "job",
        "reserve",
        "5",
        "echo first line; sleep 1; echo accuracy 0.91",
        "--expect",
        "accuracy above 0.9",
    )
    assert out.returncode == 0, out.stderr
    assert _arf(tmp_path, "--as", "experiment-team", "job", "start", "J1").returncode == 1  # not allowed yet
    k.job_allow("J1")
    started = _arf(tmp_path, "--as", "experiment-team", "job", "start", "J1")
    assert started.returncode == 0 and "background" in started.stdout
    initial = _arf(tmp_path, "job", "status", "J1").stdout
    assert "J1: running." in initial or "J1: starting." in initial
    done = _wait_settled(tmp_path, "J1")
    assert (done["exit_code"], done["actual"]) == (0, 5)
    seen = _arf(tmp_path, "job", "output", "J1").stdout
    assert "first line" in seen and "accuracy 0.91" in seen
    assert (
        _arf(tmp_path, "--as", "experiment-team", "job", "start", "J1").returncode == 1
    )  # a run starts once


def test_a_failed_run_is_recorded_as_failed(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.runs_set("auto")
    _arf(
        tmp_path,
        "--as",
        "experiment-team",
        "job",
        "reserve",
        "2",
        "echo broken >&2; exit 3",
        "--expect",
        "it trains",
    )
    assert _arf(tmp_path, "--as", "experiment-team", "job", "start", "J1").returncode == 0
    done = _wait_settled(tmp_path, "J1")
    assert done["exit_code"] == 3 and "broken" in _arf(tmp_path, "job", "output", "J1").stdout
    assert "failed" in _arf(tmp_path, "job", "status").stdout


def test_a_result_is_recorded_with_its_run(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.runs_set("auto")
    job = k.job_reserve("experiment-team", 2, "true", expect="accuracy above 0.9")
    with pytest.raises(KernelError):
        k.job_result("experiment-team", job, "accuracy", "0.91", "before the run")
    k.job_dispatch("experiment-team", job)
    k.job_settle("experiment-team", job, 2, 0)
    with pytest.raises(KernelError, match="number"):
        k.job_result("experiment-team", job, "accuracy", "very good", "x")
    k.job_result("experiment-team", job, "accuracy", "0.87", "below the expectation of 0.9")
    assert k.state().jobs[job]["results"] == [
        {"name": "accuracy", "value": "0.87", "note": "below the expectation of 0.9"}
    ]
    out = _arf(tmp_path, "--as", "experiment-team", "job", "result", job, "loss", "1e-3", "second metric")
    assert out.returncode == 0 and len(Kernel.open(tmp_path).state().jobs[job]["results"]) == 2


def test_the_page_shows_runs_and_takes_the_yes(tmp_path: Path) -> None:
    k = _study(tmp_path)
    home.remember(tmp_path)
    job = k.job_reserve(
        "experiment-team", 5, "echo hello from the run", expect="it prints hello", experiment="E01"
    )
    app, session = _page()
    seen = _get(app, session, f"/api/study?path={tmp_path}")
    assert (
        seen["runs"][0]["command"] == "echo hello from the run"
        and seen["runs"][0]["state"] == "waits for your yes"
    )
    assert [c["label"] for c in seen["choices"] if c["waiting"]] == [
        f"Allow run {job}: echo hello from the run"
    ]
    preview = _post(
        app, session, "/api/preview", {"path": str(tmp_path), "action": "allow", "fields": {"job": job}}
    )
    assert (
        "echo hello from the run" in preview["show"]
        and "it prints hello" in preview["show"]
        and "5 gpu-hours" in preview["show"]
    )
    _post(app, session, "/api/commit", {"nonce": preview["nonce"]})
    assert _arf(tmp_path, "--as", "experiment-team", "job", "start", job).returncode == 0
    _wait_settled(tmp_path, job)
    out = _get(app, session, f"/api/run-output?path={tmp_path}&job={job}")
    assert "hello from the run" in out["text"]
    assert app.handle("GET", f"/api/run-output?path={tmp_path}&job=../../etc/passwd", session, b"")[0] == 400
    labels = [c["label"] for c in _get(app, session, f"/api/study?path={tmp_path}")["choices"]]
    assert "Let the team start runs without asking me, inside the budget" in labels


def test_a_record_made_under_earlier_rules_starts_runs_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from arf_kernel import spec

    monkeypatch.setattr(spec, "RULES_VERSION", "arf-rules-0.3")
    _through(tmp_path, 3)
    monkeypatch.undo()
    again = Kernel.open(tmp_path)
    job = again.job_reserve("experiment-team", 1, "true")
    assert again.job_dispatch("experiment-team", job) == "true"


def test_the_supervisor_runs_only_a_run_that_the_kernel_has_started(tmp_path: Path) -> None:
    k = _study(tmp_path)
    job = k.job_reserve("experiment-team", 1, "touch it-ran", expect="it runs")
    out = _arf(tmp_path, "--as", "experiment-team", "job", "_supervise", job)
    assert out.returncode == 1 and not (tmp_path / "it-ran").exists()
    assert Kernel.open(tmp_path).state().jobs[job]["state"] == "reserved"
