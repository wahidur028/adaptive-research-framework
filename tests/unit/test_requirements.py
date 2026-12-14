"""Requirements of the owner's framework package that version 0.1.1 had dropped.

Each test names the section of the package it comes from. They were written before the code.
"""

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest
from test_kernel import BRIEF, _through, _write
from test_study_types import _complete, _start

from arf_kernel import exposure, spec
from arf_kernel.cli import status
from arf_kernel.kernel import Kernel, KernelError

ROOT = Path(__file__).resolve().parents[2]
ARF = [sys.executable, str(ROOT / "plugin" / "bin" / "arf")]
FIXTURE = ROOT / "tests" / "fixtures" / "exposure-example.json"


# ---- methodology: nine design branches, each with a way through the framework ------------------


def test_every_design_branch_of_the_package_has_a_study_type() -> None:
    assert len(spec.DESIGN_BRANCHES) == 9
    assert set(spec.DESIGN_BRANCHES.values()) <= set(spec.PROFILES)
    for branch in (
        "theory or mathematics",
        "qualitative inquiry",
        "historical or interpretive study",
        "exploratory study",
    ):
        assert branch in spec.DESIGN_BRANCHES


def test_every_study_type_attacks_the_idea_and_reviews_the_plan_before_the_work() -> None:
    for name, stages in spec.PROFILES.items():
        assert stages[2]["report"] == ["red-team", "devils-advocate"] and stages[2]["accept"] == [
            "adjudicator"
        ], name
        assert "protocol" in stages[3]["artifacts"] and stages[3]["accept"] == ["design-reviewer"], name
        assert stages[-1]["accept"] == ["contribution-panel"], name


def test_only_a_study_with_a_confirmation_run_asks_for_a_freeze() -> None:
    with_freeze = {
        name
        for name, stages in spec.PROFILES.items()
        if any("analysis-freeze" in st["artifacts"] for st in stages)
    }
    assert with_freeze == {"experiment"}
    for name in ("theory", "qualitative", "review", "exploratory"):
        assert any("claim-audit" in st["artifacts"] for st in spec.PROFILES[name]), name
    assert any("proof" in st["artifacts"] for st in spec.PROFILES["theory"])


# ---- section 8: the four execution modes -------------------------------------------------------


@pytest.mark.parametrize(
    ("study", "mode"),
    [("experiment", "FULL_EXECUTION"), ("exploratory", "FULL_EXECUTION"), ("review", "NONEMPIRICAL_EXECUTION"),
     ("theory", "NONEMPIRICAL_EXECUTION"), ("qualitative", "NONEMPIRICAL_EXECUTION"), ("blueprint", "BLUEPRINT_ONLY")],
)  # fmt: skip
def test_the_execution_mode_follows_the_study_type(tmp_path: Path, study: str, mode: str) -> None:
    k = _start(tmp_path, {**BRIEF, "study_type": study})
    assert status(k, k.state())["mode"] == mode


def test_a_mode_that_does_not_fit_the_study_type_is_refused(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    with pytest.raises(KernelError, match="execution_mode"):
        k.brief_propose(
            "research-lead", {**BRIEF, "study_type": "review", "execution_mode": "FULL_EXECUTION"}
        )
    with pytest.raises(KernelError, match="execution_mode"):
        k.brief_propose("research-lead", {**BRIEF, "execution_mode": "SOMETIMES"})


def test_limited_execution_must_end_with_the_follow_on_blueprint(tmp_path: Path) -> None:
    k = _start(tmp_path, {**BRIEF, "execution_mode": "LIMITED_EXECUTION"})
    s = k.state()
    assert status(k, s)["mode"] == "LIMITED_EXECUTION"
    assert s.stages[-1]["artifacts"] == ["manuscript", "report", "blueprint"]
    assert spec.PROFILES["experiment"][-1]["artifacts"] == [
        "manuscript",
        "report",
    ]  # the shared rules are not changed


# ---- section 7: the Exposure Score ---------------------------------------------------------------


def _record(ratings: list[object]) -> dict[str, object]:
    return {
        "dimensions": [
            {"id": f"D{i + 1}", "rating": r, "rationale": "because"} for i, r in enumerate(ratings)
        ]
    }


def test_the_score_matches_the_packages_own_example() -> None:
    got = exposure.score(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert got == {
        "low": 2222,
        "high": 4444,
        "coverage": 7778,
    }  # the package's calculator prints 22.22, 44.44, 77.78


def test_an_unknown_rating_widens_the_interval_and_never_counts_as_zero() -> None:
    assert exposure.score(_record(["U"] * 9)) == {"low": 0, "high": 10000, "coverage": 0}
    assert exposure.score(_record([4] * 9)) == {"low": 10000, "high": 10000, "coverage": 10000}
    ranged = exposure.score(_record([[1, 3], 0, 0, 0, 0, 0, 0, 0, None]))
    assert ranged["low"] == round(Fraction(25 * 1 * 100, 9)) and ranged["high"] == round(
        Fraction(25 * (3 + 4) * 100, 9)
    )
    assert ranged["coverage"] == round(Fraction(100 * 8 * 100, 9))


@pytest.mark.parametrize(
    "bad",
    [
        {"dimensions": []},
        _record([0] * 8),
        _record([5, 0, 0, 0, 0, 0, 0, 0, 0]),
        _record([True, 0, 0, 0, 0, 0, 0, 0, 0]),
        _record([[3, 1], 0, 0, 0, 0, 0, 0, 0, 0]),
        {
            "dimensions": [{"id": f"D{i + 1}", "rating": 1} for i in range(9)]
        },  # a known rating with no rationale
        {"dimensions": [{"id": "D1", "rating": "U"} for _ in range(9)]},  # the same dimension nine times
        {"dimensions": [{"id": f"D{i + 1}", "rating": "U", "weight": 0} for i in range(9)]},
        [1, 2, 3],
    ],
)
def test_a_malformed_exposure_record_is_refused(bad: object) -> None:
    with pytest.raises(exposure.ExposureError):
        exposure.score(bad)


def test_the_exposure_artifact_is_checked_and_its_interval_is_shown(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    with pytest.raises(KernelError, match="exposure"):
        k.artifact_register("research-team", "exposure-score", _write(k.root, "exposure.md", "low, trust me"))
    (k.root / "exposure.json").write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    k.artifact_register("research-team", "exposure-score", "exposure.json")
    st = status(k, k.state())
    assert st["exposure"] == {"low": "22.22", "high": "44.44", "coverage": "77.78"}


def test_the_command_line_gives_a_template_that_passes_its_own_check(tmp_path: Path) -> None:
    out = subprocess.run(
        [*ARF, "exposure", "template"], cwd=tmp_path, capture_output=True, text=True, check=True
    )
    template = json.loads(out.stdout)
    assert [d["id"] for d in template["dimensions"]] == list(spec.EXPOSURE_DIMENSIONS)
    (tmp_path / "e.json").write_text(out.stdout, encoding="utf-8")
    check = subprocess.run(
        [*ARF, "exposure", "check", "e.json"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert check.returncode == 0 and "0.00 to 100.00" in check.stdout and "coverage 0.00%" in check.stdout


# ---- section 12: workflow status ------------------------------------------------------------------


def test_the_status_says_what_waits_for_the_researcher(tmp_path: Path) -> None:
    k = _start(tmp_path, BRIEF)
    for stage in (1, 2):
        _complete(k, stage)
    st = status(k, k.state())  # stage 3: the budget is missing, but the design is not written yet either
    assert st["workflow"] == "WORKING" and any("arf budget" in w for w in st["waiting_for_researcher"])
    for kind in spec.STAGES[3]["artifacts"]:
        k.artifact_register("architecture-team", kind, _write(k.root, f"{kind}.md"))
    k.review_submit(
        "design-reviewer", k.review_request("research-lead", 3, "design-reviewer"), "accept", "ok"
    )
    assert status(k, k.state())["workflow"] == "WAITING_FOR_OWNER"  # now only the researcher's step is left
    k.budget_set(40, "gpu-hours")
    st = status(k, k.state())
    assert st["workflow"] == "WORKING" and st["waiting_for_researcher"] == []


def test_a_frozen_analysis_without_its_confirmation_is_ready_for_validation(tmp_path: Path) -> None:
    k = _through(tmp_path, 5)
    k.artifact_register("experiment-team", "analysis-freeze", _write(k.root, "freeze.md"))
    assert status(k, k.state())["workflow"] == "READY_FOR_VALIDATION"


# ---- section 9: a reservation is never lost and never silently reused ------------------------------


def test_a_reservation_that_will_not_run_can_be_cancelled_and_frees_its_budget(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    job = k.job_reserve("experiment-team", 30, "true", expect="it runs")
    with pytest.raises(KernelError, match="over budget"):
        k.job_reserve("experiment-team", 20, "true", expect="it runs")
    k.job_cancel("experiment-team", job)
    s = k.state()
    assert s.jobs[job]["state"] == "cancelled" and s.committed == 0
    with pytest.raises(KernelError):
        k.job_dispatch("experiment-team", job)
    with pytest.raises(KernelError):
        k.job_cancel("experiment-team", job)
    started = k.job_reserve("experiment-team", 20, "true", expect="it runs")
    k.job_dispatch("experiment-team", started)
    with pytest.raises(KernelError, match="started"):
        k.job_cancel("experiment-team", started)  # an unknown outcome does not release the budget


# ---- a record made by an earlier version still opens ------------------------------------------------


def test_a_record_made_under_earlier_rules_still_opens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(spec, "RULES_VERSION", "arf-rules-0.2")
    k = Kernel.create(tmp_path, "old")
    k.brief_propose("research-lead", {**BRIEF, "study_type": "review"})
    monkeypatch.undo()
    again = Kernel.open(tmp_path)
    s = again.state()
    assert again.store.rules == "arf-rules-0.2" and s.brief_version == 1
    again.brief_confirm(1)
    assert status(again, again.state())["rules"] == {"record": "arf-rules-0.2", "kernel": spec.RULES_VERSION}
