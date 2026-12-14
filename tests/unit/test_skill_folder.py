"""The research skill as a structured folder (owner instruction of 2 Dec 2026), and the commands that hand it out.

The rules checked here are those of Anthropic's guide to writing skills: a short main file, deeper material
in files one level below it, a list of contents in a long reference, checklists, templates, examples,
and at least three test scenarios. Written before the release, with the content.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from test_kernel import _start, _through

from arf_kernel import claims, exposure, guides, shelf, spec, stats
from arf_kernel.kernel import Kernel, KernelError

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugin" / "skills" / "research"
EVALS = ROOT / "evals" / "skills" / "research"
ARF = [sys.executable, str(ROOT / "plugin" / "bin" / "arf")]


def _arf(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*ARF, *args], cwd=cwd, capture_output=True, text=True, check=False)


# ---- the shape of the folder ------------------------------------------------------------------------------


def test_the_main_file_is_short_and_has_a_name_and_a_description() -> None:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("\n---", 1)[0]
    name = re.search(r"^name: (.+)$", front, re.M)
    description = shelf.describe(text)
    assert name and re.fullmatch(r"[a-z0-9-]{1,64}", name.group(1))
    assert 0 < len(description) <= 1024 and "<" not in description
    assert "description: >-" in front, (
        "a folded text: a strict reader refuses a colon and a space in a plain value"
    )
    assert len(text.splitlines()) < 500, "the main file of a skill stays under 500 lines"


def test_every_guide_exists_and_the_folder_holds_no_guide_that_is_not_listed() -> None:
    on_disk = {file.stem for file in (SKILL / "references").glob("*.md")}
    assert on_disk == set(guides.GUIDES)
    assert not [p for p in (SKILL / "references").iterdir() if p.is_dir()], "references stay one level deep"


@pytest.mark.parametrize("name", sorted(guides.GUIDES))
def test_each_guide_has_contents_a_checklist_and_no_dated_or_placeholder_text(name: str) -> None:
    text = guides.guide(name)
    assert text.startswith("# ")
    assert "## Contents" in text, "a reference file starts with a list of its contents"
    listed = re.findall(r"^- (.+)$", text.split("## Contents", 1)[1].split("\n## ", 1)[0], re.M)
    heads = re.findall(r"^## (.+)$", text, re.M)
    assert listed and all(entry in heads for entry in listed), "the contents name sections that exist"
    if name != "skill-libraries":
        assert "- [ ]" in text, "a guide ends with a checklist to go through before the file is registered"
    assert not re.search(r"\bTODO\b|\bTBD\b|lorem ipsum", text, re.I)
    assert "\\" not in text.replace("\\n", ""), "paths in a skill use forward slashes"
    assert len(text.splitlines()) < 500


def test_a_guide_names_only_commands_guides_templates_and_examples_that_exist() -> None:
    parser_help = _arf("--help", cwd=ROOT).stdout
    texts = [*(ROOT / "plugin" / "skills").rglob("*.md"), *(ROOT / "plugin" / "agents").glob("*.md")]
    assert len(texts) > 50
    for file in texts:
        text = file.read_text(encoding="utf-8")
        for name in re.findall(r"arf guide ([a-z][a-z-]+)", text):
            assert name in guides.GUIDES, f"{file.name} names the guide '{name}'"
        for kind in re.findall(r"arf template ([a-z][a-z-]+)", text):
            assert kind in guides.templates(), f"{file.name} names the template '{kind}'"
        for name in re.findall(r"arf example ([a-z][a-z-]+)", text):
            assert name in guides.EXAMPLES, f"{file.name} names the example '{name}'"
        for verb in re.findall(r"`arf (?:--as [a-zA-Z-]+ )?([a-z]+)", text):
            assert verb in parser_help or verb == "app", f"{file.name} names the command 'arf {verb}'"


def test_no_guide_sends_the_researcher_to_a_terminal_or_hands_out_a_researcher_command() -> None:
    for name in guides.GUIDES:
        text = guides.guide(name)
        assert not re.search(r"open a terminal|command prompt|in (a|your|the) terminal", text, re.I), name
        for command in ("arf confirm", "arf allow", "arf decide", "arf budget", "arf answer", "arf overrule"):
            assert f"`{command}" not in text, f"{name} tells the team to run '{command}'"


def test_the_reviewing_guide_uses_the_kernels_words_for_the_weight_of_a_finding() -> None:
    text = guides.guide("reviewing")
    assert "critical|major|minor" in text and "fatal" not in text.lower()
    assert "arf --as ROLE finding open STAGE" in text


def test_the_contribution_panel_can_load_the_manuscript_review_guide(tmp_path: Path) -> None:
    panel = (ROOT / "plugin" / "agents" / "contribution-panel.md").read_text(encoding="utf-8")
    assert "`arf guide manuscript-review`" in panel
    out = _arf("--as", "contribution-panel", "guide", "manuscript-review", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    for criterion in ("Scope", "Novelty", "Validity", "Data", "Clarity", "Compliance", "Advancement"):
        assert f"| **{criterion}** |" in out.stdout
    for priority, severity in enumerate(spec.SEVERITIES):
        assert f"| P{priority} | `{severity}` |" in out.stdout
    assert "Unspecified / Unverified" in out.stdout and "Claims vs. Evidence Check" in out.stdout


def test_the_skill_names_in_the_library_guide_are_skills_that_arf_lists() -> None:
    listed = {
        meta["id"]
        for lib in json.loads((ROOT / "src" / "arf_kernel" / "libraries.json").read_text())["libraries"]
        for meta in lib["skills"].values()
    }
    table = guides.guide("skill-libraries").split("## Which skill for which step", 1)[1].split("\n## ", 1)[0]
    named = set(re.findall(r"`([a-z0-9][a-z0-9-]+)`", table)) - {"arf"}
    named = {n for n in named if not n.startswith("arf ")}
    assert named, "the table names skills"
    assert named <= listed, f"not listed by ARF: {sorted(named - listed)}"


# ---- templates -----------------------------------------------------------------------------------------------


def test_every_artifact_kind_of_every_study_type_has_a_template_and_so_has_the_plan() -> None:
    wanted = {kind for stages in spec.PROFILES.values() for stage in stages for kind in stage["artifacts"]}
    assert len(wanted) == 22
    for kind in [*wanted, "brief"]:
        text = guides.template(kind)
        assert len(text) > 80, kind
    files = {file.name for file in (SKILL / "assets" / "templates").iterdir()}
    own = {f"{kind}.md" for kind in wanted - set(guides.CHECKED)} | {"brief.json"}
    assert own <= files
    assert files - own == set(guides.CHECKED.values()), (
        "the other files are copies of the kernel's own templates"
    )


def test_the_templates_of_checked_kinds_in_the_folder_are_the_kernels_own() -> None:
    for kind, name in guides.CHECKED.items():
        on_disk = (SKILL / "assets" / "templates" / name).read_text(encoding="utf-8").rstrip()
        assert on_disk == guides.kernel_template(kind), f"run tools/build_plugin.py: {name} is stale"


def test_the_kernel_accepts_its_own_templates_and_the_plan_template(tmp_path: Path) -> None:
    known = claims.check_claims(guides.template("claims"))
    assert claims.check_protocol(guides.template("protocol"), known)
    assert claims.check_audit(guides.template("claim-audit"), known)
    exposure.score(json.loads(guides.template("exposure-score")))
    k = Kernel.create(tmp_path, "t")
    assert k.brief_propose("research-lead", json.loads(guides.template("brief"))) == 1


def test_each_template_names_a_guide_that_exists() -> None:
    for file in (SKILL / "assets" / "templates").glob("*.md"):
        if file.name in guides.CHECKED.values():
            continue
        named = re.findall(r"arf guide ([a-z-]+)", file.read_text(encoding="utf-8"))
        assert named and all(name in guides.GUIDES for name in named), file.name


# ---- examples ------------------------------------------------------------------------------------------------


def test_every_example_says_that_it_is_invented() -> None:
    for name in guides.EXAMPLES:
        assert "INVENTED EXAMPLE" in guides.example(name)[:400], name
    assert "invented" in (SKILL / "examples" / "README.md").read_text(encoding="utf-8").lower()


def test_the_examples_of_checked_kinds_pass_the_kernels_checks(tmp_path: Path) -> None:
    known = claims.check_claims(guides.example("claims"))
    assert set(known) == {"C01", "C02", "C03"}
    assert claims.check_protocol(guides.example("protocol"), known) == {"E01": ["C01", "C03"], "E02": ["C02"]}
    assert claims.check_audit(guides.example("claim-audit"), known)["C02"] == "inconclusive"
    k = Kernel.create(tmp_path, "t")
    assert k.brief_propose("research-lead", json.loads(guides.example("brief"))) == 1


def test_the_numbers_in_the_results_example_are_what_the_calculator_gives() -> None:
    result = stats.analyse(json.loads((SKILL / "examples" / "numbers.json").read_text(encoding="utf-8")))
    text = guides.example("results")
    dense = result["comparisons"]["dense"]
    assert f"{dense['difference']:.3f}" in text
    assert f"interval {dense['low']:.3f} to {dense['high']:.3f}" in text
    assert f"p = {dense['p']:.4f}" in text and f"{dense['p_holm']:.3f}" in text
    for method in result["methods"].values():
        assert f"{method['mean']:.3f}" in text
    assert "0.0625" in text and "significance at 0.05" in text, "the example reads five runs honestly"


# ---- test scenarios ------------------------------------------------------------------------------------------


def test_the_skill_has_at_least_three_scenarios_in_the_recommended_form() -> None:
    files = sorted(EVALS.glob("*.json"))
    assert len(files) >= 3
    for file in files:
        case = json.loads(file.read_text(encoding="utf-8"))
        assert set(case) == {"skills", "query", "files", "expected_behavior"}, file.name
        assert case["skills"] == ["research"] and case["query"].strip()
        assert len(case["expected_behavior"]) >= 3 and all(
            isinstance(b, str) for b in case["expected_behavior"]
        )
    note = (EVALS / "README.md").read_text(encoding="utf-8")
    assert "not yet run" in note, "nothing may suggest that the scenarios were run"


def test_the_expected_answers_of_the_scenarios_do_not_ship_with_the_skill() -> None:
    """A team that can read the expected behaviour of a test is not tested by it."""
    assert not (SKILL / "evals").exists()
    shipped = [
        p
        for p in (ROOT / "plugin").rglob("*")
        if p.is_file() and "expected_behavior" in p.read_text(errors="ignore")
    ]
    assert shipped == [], "the plugin is what the installer copies; the scenarios stay outside it"
    assert "evals" not in (ROOT / "install.sh").read_text(encoding="utf-8")


# ---- the commands --------------------------------------------------------------------------------------------


def test_guide_template_and_example_work_in_any_folder_also_outside_a_study(tmp_path: Path) -> None:
    listing = _arf("guide", cwd=tmp_path)
    assert listing.returncode == 0 and all(name in listing.stdout for name in guides.GUIDES)
    one = _arf("guide", "statistics", cwd=tmp_path)
    assert one.returncode == 0 and one.stdout.startswith("# Statistics")
    assert _arf("template", "results", cwd=tmp_path).stdout.startswith("# Results")
    assert json.loads(_arf("template", "brief", cwd=tmp_path).stdout)["study_type"] == "experiment"
    assert "INVENTED EXAMPLE" in _arf("example", "claims", cwd=tmp_path).stdout
    wrong = _arf("guide", "no-such-guide", cwd=tmp_path)
    assert wrong.returncode != 0


def test_the_manuscript_template_has_a_review_layout_without_changing_artifact_kinds(tmp_path: Path) -> None:
    experimental = _arf("template", "manuscript", cwd=tmp_path)
    review = _arf("template", "manuscript", "--review", cwd=tmp_path)
    assert experimental.returncode == review.returncode == 0
    assert "## 4 Experimental setup" in experimental.stdout
    assert "## Search and selection methods" in review.stdout
    assert "## Thematic synthesis" in review.stdout
    assert "Experimental setup" not in review.stdout
    for manuscript in (experimental.stdout, review.stdout):
        assert "Discussion and limitations" in manuscript and "## References" in manuscript
        assert "## Claims and evidence map" not in manuscript
    assert spec.REVIEW_STAGES[-1]["artifacts"] == ["manuscript", "report"]
    invalid = _arf("template", "report", "--review", cwd=tmp_path)
    assert invalid.returncode != 0 and "--review only with the manuscript template" in invalid.stderr


def test_the_copy_of_the_kernel_in_the_plugin_finds_the_skill_folder_beside_it() -> None:
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); from arf_kernel import guides; print(guides.folder())"
    )
    out = subprocess.run(
        [sys.executable, "-c", code, str(ROOT / "plugin" / "lib")], capture_output=True, text=True, check=True
    )
    assert Path(out.stdout.strip()) == SKILL


@pytest.mark.parametrize("name", ["../SKILL", "../../../bin/arf", "/etc/passwd", "claims/../../SKILL", ""])
def test_a_name_cannot_reach_a_file_outside_the_three_folders(name: str) -> None:
    with pytest.raises(KernelError, match="there is no guide"):
        guides.guide(name)
    with pytest.raises(KernelError, match="there is no template"):
        guides.template(name)
    with pytest.raises(KernelError, match="there is no example"):
        guides.example(name)


def test_a_missing_skill_folder_is_said_plainly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guides, "folder", lambda: tmp_path)
    with pytest.raises(KernelError, match="cannot be read"):
        guides.guide("claims")


def test_status_names_the_guides_and_templates_of_the_stage(tmp_path: Path) -> None:
    for name in ("a", "b", "c"):
        (tmp_path / name).mkdir()
    Kernel.create(tmp_path / "a", "t")
    assert "arf template brief" in _arf("status", cwd=tmp_path / "a").stdout
    Kernel.open(tmp_path / "a").brief_propose("research-lead", json.loads(guides.template("brief")))
    assert "arf template brief" not in _arf("status", cwd=tmp_path / "a").stdout, (
        "a plan that exists is not started again"
    )
    _start(tmp_path / "b")
    stage_one = _arf("status", cwd=tmp_path / "b").stdout
    assert "Guides for this stage (arf guide NAME): problem-and-gap" in stage_one
    assert "(arf template KIND): problem-evidence, gap-claim" in stage_one
    _through(tmp_path / "c", 2)
    assert "experiment-design, statistics" in _arf("status", cwd=tmp_path / "c").stdout


def test_the_protocol_guide_follows_the_study_type() -> None:
    assert guides.for_kinds("experiment", ["protocol"]) == ["experiment-design", "statistics"]
    assert guides.for_kinds("review", ["protocol"]) == ["systematic-review"]
    assert guides.for_kinds("theory", ["protocol"]) == ["theory-and-qualitative"]
    assert guides.for_kinds("experiment", ["results", "results"]) == ["statistics", "llm-evaluation"]
    for stages in spec.PROFILES.values():
        for stage in stages:
            for kind in stage["artifacts"]:
                assert guides.FOR_KIND[kind], f"no guide for '{kind}'"


def test_a_closed_study_is_not_told_to_start_files(tmp_path: Path) -> None:
    k = Kernel.create(tmp_path, "t")
    k.close("BLOCKED", "no data")
    assert "arf template" not in _arf("status", cwd=tmp_path).stdout


def test_the_record_notes_which_guide_a_team_was_given(tmp_path: Path) -> None:
    k = _start(tmp_path)
    assert _arf("--as", "research-team", "guide", "problem-and-gap", cwd=tmp_path).stdout.startswith(
        "# Problem and gap"
    )
    used = Kernel.open(tmp_path).state().skills_used
    assert used["arf-guide:problem-and-gap"]["sha256"] == guides.sha256("problem-and-gap")
    assert used["arf-guide:problem-and-gap"]["commit"].startswith("arf-")
    events = len(Kernel.open(tmp_path).store)
    _arf("--as", "research-team", "guide", "problem-and-gap", cwd=tmp_path)
    assert len(Kernel.open(tmp_path).store) == events, "the same text is noted once"
    _arf("guide", cwd=tmp_path)
    assert len(Kernel.open(tmp_path).store) == events, "the list of guides is not a use"
    k.pause()
    paused = _arf("--as", "research-team", "guide", "claims", cwd=tmp_path)
    assert paused.returncode == 0 and paused.stdout.startswith("# Claims"), (
        "a guide can be read in a paused study"
    )
    assert Kernel.open(tmp_path).store.verify()


def test_the_list_of_guides_names_the_forms_for_a_task_between_teams(tmp_path: Path) -> None:
    listing = _arf("guide", cwd=tmp_path).stdout
    assert "For a task between teams: work-order, return-report" in listing
    assert guides.templates()[-2:] == ["work-order", "return-report"] and len(guides.templates()) == 25


def test_a_guide_can_be_read_in_a_study_whose_record_cannot_be_opened(tmp_path: Path) -> None:
    _start(tmp_path)
    (tmp_path / ".arf" / "record.db").write_bytes(b"not a record")
    out = _arf("--as", "research-team", "guide", "claims", cwd=tmp_path)
    assert out.returncode == 0 and out.stdout.startswith("# Claims"), out.stderr
