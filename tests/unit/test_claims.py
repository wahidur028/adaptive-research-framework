"""Checked formats for claims, experiments and the claim audit (owner decision of 1 Dec 2026).

The format follows the Agent-Native Research Artifact schema of Orchestra Research (MIT licence).
Written before the code.
"""

import subprocess
import sys
from pathlib import Path

import pytest
from test_kernel import BRIEF, _through, _write

from arf_kernel import claims, spec
from arf_kernel.cli import status
from arf_kernel.kernel import Kernel, KernelError

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]

CLAIMS = """# Claims

## C01: G needs fewer measurements than OMP
- **Statement**: At sparsity 10, G recovers the signal from fewer measurements than OMP.
- **Status**: hypothesis
- **Falsification criteria**: OMP reaches 95% recovery with the same or fewer measurements in 500 trials.
- **Proof**: []
- **Evidence basis**: none yet
- **Dependencies**: none

## C02: The gain holds with noise
- **Statement**: The gain of C01 remains at 20 dB noise.
- **Status**: hypothesis
- **Falsification criteria**: The measured gain at 20 dB is inside the run-to-run variation.
- **Proof**: []
- **Dependencies**: C01
"""

PROTOCOL = """# Protocol

## E01: Measurement sweep
- **Verifies**: C01
- **Setup**:
  - Signals of length 256, sparsity 10, 500 trials
- **Procedure**:
  1. Sweep the number of measurements from 20 to 120.
- **Metrics**: recovery rate
- **Expected outcome**: G reaches 95% recovery with fewer measurements than OMP.
- **Baselines**: OMP, CoSaMP

## E02: Noise sweep
- **Verifies**: C01, C02
- **Setup**: as E01, with noise at 20 dB
- **Procedure**: repeat E01
- **Metrics**: recovery rate
- **Expected outcome**: the order of the methods stays the same
- **Baselines**: OMP
"""

AUDIT = """# Claim audit

## C01: G needs fewer measurements than OMP
- **Status**: supported
- **Evidence basis**: Table 1: G reaches 95% at 62 measurements, OMP at 74, 500 trials each.
- **Proof**: E01

## C02: The gain holds with noise
- **Status**: refuted
- **Evidence basis**: Table 2: the difference at 20 dB is inside the variation.
- **Proof**: E02
"""


# ---- the formats themselves ---------------------------------------------------------------------


def test_a_good_claims_file_is_read() -> None:
    assert claims.check_claims(CLAIMS) == {"C01": "hypothesis", "C02": "hypothesis"}


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (
            (
                "- **Falsification criteria**: OMP reaches 95% recovery with the same or fewer measurements in 500 trials.\n",
                "",
            ),
            "Falsification criteria",
        ),
        (
            (
                "- **Status**: hypothesis\n- **Falsification criteria**: OMP",
                "- **Status**: proven\n- **Falsification criteria**: OMP",
            ),
            "Status",
        ),
        (("- **Dependencies**: C01", "- **Dependencies**: C09"), "C09"),
        (("## C02: The gain holds with noise", "## C01: The gain holds with noise"), "twice"),
        (("- **Statement**: The gain of C01 remains at 20 dB noise.", "- **Statement**:"), "Statement"),
    ],
)
def test_a_claims_file_with_a_gap_is_refused_and_the_message_names_the_gap(
    change: tuple[str, str], says: str
) -> None:
    with pytest.raises(claims.FormatError, match=says):
        claims.check_claims(CLAIMS.replace(*change))


def test_free_text_is_not_a_claims_file() -> None:
    with pytest.raises(claims.FormatError, match="## C01"):
        claims.check_claims("Our method is the best.")


def test_a_protocol_must_test_every_open_claim_with_known_ids() -> None:
    known = claims.check_claims(CLAIMS)
    assert claims.check_protocol(PROTOCOL, known) == {"E01": ["C01"], "E02": ["C01", "C02"]}
    with pytest.raises(claims.FormatError, match="C02 has no experiment"):
        claims.check_protocol(PROTOCOL.replace("- **Verifies**: C01, C02", "- **Verifies**: C01"), known)
    with pytest.raises(claims.FormatError, match="C07"):
        claims.check_protocol(PROTOCOL.replace("- **Verifies**: C01\n", "- **Verifies**: C07\n"), known)
    with pytest.raises(claims.FormatError, match="Baselines"):
        claims.check_protocol(PROTOCOL.replace("- **Baselines**: OMP, CoSaMP\n", ""), known)


def test_an_audit_covers_every_claim_and_a_supported_claim_names_its_evidence() -> None:
    known = claims.check_claims(CLAIMS)
    assert claims.check_audit(AUDIT, known) == {"C01": "supported", "C02": "refuted"}
    with pytest.raises(claims.FormatError, match="C02"):
        claims.check_audit(AUDIT.split("## C02")[0], known)
    with pytest.raises(claims.FormatError, match="Evidence basis"):
        claims.check_audit(
            AUDIT.replace(
                "- **Evidence basis**: Table 1: G reaches 95% at 62 measurements, OMP at 74, 500 trials each.\n",
                "",
            ),
            known,
        )
    with pytest.raises(claims.FormatError, match="Status"):
        claims.check_audit(AUDIT.replace("- **Status**: refuted", "- **Status**: hypothesis"), known)


def test_the_templates_pass_their_own_checks() -> None:
    known = claims.check_claims(claims.template("claims"))
    claims.check_protocol(claims.template("protocol"), known)
    claims.check_audit(claims.template("claim-audit"), known)


# ---- in the kernel ----------------------------------------------------------------------------------


def test_the_kernel_refuses_a_claims_file_that_is_not_in_the_format(tmp_path: Path) -> None:
    k = _through(tmp_path, 1)
    (k.root / "claims.md").write_text("Our method is the best.", encoding="utf-8")
    with pytest.raises(KernelError, match="arf template claims"):
        k.artifact_register("research-team", "claims", "claims.md")
    (k.root / "claims.md").write_text(CLAIMS, encoding="utf-8")
    k.artifact_register("research-team", "claims", "claims.md")
    assert k.state().artifacts["claims"]["claims"] == {"C01": "hypothesis", "C02": "hypothesis"}


def test_a_protocol_is_checked_against_the_claims_and_must_be_checked_again_when_they_change(
    tmp_path: Path,
) -> None:
    k = _through(tmp_path, 2)
    (k.root / "protocol.md").write_text(PROTOCOL.replace("C01, C02", "C01, C05"), encoding="utf-8")
    with pytest.raises(KernelError, match="C05"):
        k.artifact_register("architecture-team", "protocol", "protocol.md")
    k.artifact_register("architecture-team", "protocol", _write(k.root, "protocol.md"))
    assert k.gate_blockers(k.state(), 3) and not any(
        "claims changed" in b for b in k.gate_blockers(k.state(), 3)
    )
    k.artifact_register("research-team", "claims", _write(k.root, "claims.md", "a new wording"))
    assert any("claims changed after 'protocol' was checked" in b for b in k.gate_blockers(k.state(), 3))


def test_an_experiment_ends_with_an_audit_of_every_claim(tmp_path: Path) -> None:
    k = _through(tmp_path, 5)
    assert "claim-audit" in k.state().stages[6]["artifacts"]
    (k.root / "audit.md").write_text("All good.", encoding="utf-8")
    with pytest.raises(KernelError, match="arf template claim-audit"):
        k.artifact_register("experiment-team", "claim-audit", "audit.md")
    k.artifact_register("experiment-team", "claim-audit", _write(k.root, "claim-audit.md"))
    st = status(k, k.state())
    assert st["claims"] and set(st["claims"].values()) <= set(spec.AUDIT_STATUSES)


def test_a_review_needs_the_claim_format_but_no_experiments(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", {**BRIEF, "study_type": "review"})
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    from test_study_types import _complete

    _complete(k, 1)
    with pytest.raises(KernelError, match="arf template claims"):
        k.artifact_register("research-team", "claims", _write(k.root, "c.md", "free text") and "c.md")
    _complete(k, 2)
    (k.root / "protocol.md").write_text("How we search and appraise. No experiments.", encoding="utf-8")
    k.artifact_register("research-team", "protocol", "protocol.md")


def test_a_record_made_under_earlier_rules_keeps_its_free_form_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(spec, "RULES_VERSION", "arf-rules-0.3")
    k = Kernel.create(tmp_path, "old")
    k.brief_propose("research-lead", BRIEF)
    k.brief_confirm(1)
    k.gate_pass("research-lead", 0)
    monkeypatch.undo()
    again = Kernel.open(tmp_path)
    (tmp_path / "claims.md").write_text("free text, as before", encoding="utf-8")
    for kind in ("problem-evidence", "gap-claim"):
        again.artifact_register("research-team", kind, _write(tmp_path, f"{kind}.md"))
    again.review_submit(
        "evidence-verifier", again.review_request("research-lead", 1, "evidence-verifier"), "accept", "ok"
    )
    again.gate_pass("research-lead", 1)
    again.artifact_register("research-team", "claims", "claims.md")
    assert again.state().stages[6]["artifacts"] == ["analysis-freeze", "confirmation-result"]


# ---- at the command line ------------------------------------------------------------------------------


def test_the_command_line_gives_templates_and_checks_files(tmp_path: Path) -> None:
    for kind in ("claims", "protocol", "claim-audit"):
        out = subprocess.run(
            [*ARF, "template", kind], cwd=tmp_path, capture_output=True, text=True, check=True
        )
        (tmp_path / f"{kind}.md").write_text(out.stdout, encoding="utf-8")
    assert (
        subprocess.run(
            [*ARF, "check", "claims", "claims.md"], cwd=tmp_path, capture_output=True, text=True, check=False
        ).returncode
        == 0
    )
    ok = subprocess.run(
        [*ARF, "check", "protocol", "protocol.md", "--claims", "claims.md"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0 and "2 experiments" in ok.stdout
    (tmp_path / "bad.md").write_text("nothing", encoding="utf-8")
    bad = subprocess.run(
        [*ARF, "check", "claims", "bad.md"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert bad.returncode == 1 and bad.stderr.startswith("arf: ") and "Traceback" not in bad.stderr
