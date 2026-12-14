"""The skills that ship in the plugin: their structure, their bindings to the agents, and their catalog.

From the second reviewer's skill build contract of 2 Dec 2026. Each test changes one thing in a copy of the
plugin and expects the checker to name it. Structure only: no test here shows what an agent does with a skill.
"""

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "check_local_skills", ROOT / "tools" / "check_local_skills.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_local_skills"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool(tmp_path: Path) -> ModuleType:
    """The checker, pointed at a copy of the plugin that a test may damage."""
    module = _tool()
    shutil.copytree(ROOT / "plugin", tmp_path / "plugin", ignore=shutil.ignore_patterns("__pycache__", "lib"))
    setattr(module, "ROOT", tmp_path)  # noqa: B010 - a module made at run time has no declared names
    setattr(module, "PLUGIN", tmp_path / "plugin")  # noqa: B010
    setattr(module, "CATALOG", tmp_path / "plugin" / "skill-catalog.json")  # noqa: B010
    return module


def _has(found: list[str], words: str) -> bool:
    return any(words in line for line in found)


def test_the_shipped_skills_pass_and_the_catalog_is_current() -> None:
    module = _tool()
    assert module.problems() == []
    catalog = json.loads((ROOT / "plugin" / "skill-catalog.json").read_text(encoding="utf-8"))
    assert sorted(catalog["skills"]) == sorted(module.SKILLS) and len(catalog["skills"]) == 7
    assert "Not signed" in catalog["note"]
    assert sorted(catalog["expected_not_supplied"]) == ["academic-research-presentation"], (
        "0.7.1: academic-writing came on 2 Dec 2026; the presentation package did not"
    )


def test_each_agent_preloads_the_handoff_and_its_own_procedure() -> None:
    module = _tool()
    seen = {name: sorted(data["fields"].get("skills") or []) for name, data in module.agents().items()}
    for role in ("novelty-reviewer", "methods-reviewer", "area-chair", "handling-editor"):
        assert seen[role] == ["arf:adversarial-review", "arf:research-handoff"]
    assert len(seen) == 16 and all("arf:research-handoff" in skills for skills in seen.values())
    assert (
        seen["research-team"]
        == seen["evidence-verifier"]
        == ["arf:research-handoff", "arf:scientific-evidence"]
    )
    assert (
        seen["architecture-team"]
        == seen["experiment-team"]
        == seen["design-reviewer"]
        == ["arf:experiment-design", "arf:research-handoff"]
    )
    assert (
        seen["coding-team"]
        == seen["code-validation"]
        == ["arf:research-code-validation", "arf:research-handoff"]
    )
    for role in ("red-team", "devils-advocate", "adjudicator", "contribution-panel"):
        assert seen[role] == ["arf:adversarial-review", "arf:research-handoff"], role
    assert seen["writing-team"] == ["arf:academic-writing", "arf:research-handoff"], (
        "0.7.1: the owner's writing package is in the plugin, and the writing team preloads it"
    )
    writer = (ROOT / "plugin" / "agents" / "writing-team.md").read_text(encoding="utf-8")
    assert "`academic-research-presentation`, is not part of this version" in writer, (
        "the presentation package was not supplied: nothing claims that it is loaded"
    )
    assert "arf guide paper-writing" in writer


def test_every_agent_says_what_to_do_when_a_procedure_did_not_load() -> None:
    for file in (ROOT / "plugin" / "agents").glob("*.md"):
        text = file.read_text(encoding="utf-8")
        assert "## Your procedure" in text and "If you do not see the text of a procedure above" in text, (
            file.name
        )


def test_the_aggregate_hash_is_the_documented_one() -> None:
    import hashlib

    module = _tool()
    hashes = {"b.md": "22", "a.md": "11"}
    assert module.aggregate(hashes) == hashlib.sha256(b"a.md\x0011\nb.md\x0022\n").hexdigest()


def test_the_front_matter_reader_is_narrow_on_purpose() -> None:
    module = _tool()
    good, faults = module.front(
        "---\nname: a-b\ndescription: >-\n  One line\n  and two.\nskills:\n  - arf:x\n  - arf:y\n---\nbody\n"
    )
    assert faults == [] and good == {
        "name": "a-b",
        "description": "One line and two.",
        "skills": ["arf:x", "arf:y"],
    }
    assert module.front("no front matter")[1]
    assert _has(
        module.front("---\nname: a\ndescription: Use for: this\n---\n")[1], "strict YAML reader refuses"
    )
    assert _has(
        module.front("---\nname: a\ndescription: text # comment\n---\n")[1], "strict YAML reader refuses"
    )
    assert _has(
        module.front("---\nname: a\n    stray\n---\n")[1] + module.front("---\nstray line\n---\n")[1],
        "does not know",
    )


def test_a_changed_file_is_seen_until_the_catalog_is_written_again(tool: ModuleType) -> None:
    assert tool.problems() == []
    file = tool.PLUGIN / "skills" / "scientific-evidence" / "SKILL.md"
    file.write_text(file.read_text(encoding="utf-8") + "\nOne more sentence.\n", encoding="utf-8")
    found = tool.problems()
    assert _has(found, "does not match the skills (changed: scientific-evidence)")
    tool.CATALOG.write_text(json.dumps(tool.build(), indent=1) + "\n", encoding="utf-8")
    assert tool.problems() == []


def test_a_changed_support_file_is_seen_too(tool: ModuleType) -> None:
    (tool.PLUGIN / "skills" / "research" / "references" / "statistics.md").write_text(
        "# Changed\n", encoding="utf-8"
    )
    assert _has(tool.problems(), "changed: research")
    (tool.PLUGIN / "skills" / "research-handoff" / "assets" / "work-order.md").unlink()
    found = tool.problems()
    assert _has(found, "points to 'assets/work-order.md', which is not in the skill")


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ("name: other-name", "the name must be the folder name"),
        ("description: Short.", "it needs 40 to 1024"),
        ("description: " + "Use when long. Do not use. " * 60, "it needs 40 to 1024"),
        (
            "description: Use for a check of claims with <tags> in the text. Do not use it for prose.",
            "angle bracket",
        ),
        (
            "description: A check of claims against sources and results for the research team of a study.",
            "does not say when to use",
        ),
        (
            "description: Use when a claim must be checked against its sources and its recorded results.",
            "is not for",
        ),
        (
            "description: Use for: a check of claims against sources. Do not use it for prose edits.",
            "strict YAML reader refuses",
        ),
        ("allowed-tools: Bash", "name and description only"),
    ],
)
def test_wrong_metadata_is_named(tool: ModuleType, change: str, words: str) -> None:
    file = tool.PLUGIN / "skills" / "scientific-evidence" / "SKILL.md"
    body = file.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    key = change.split(":")[0]
    fields = {
        "name": "name: scientific-evidence",
        "description": "description: Use when a claim must be checked against sources. Do not use it for prose edits.",
    }
    lines = [change if name == key else line for name, line in fields.items()] + (
        [change] if key not in fields else []
    )
    file.write_text("---\n" + "\n".join(lines) + "\n---\n" + body, encoding="utf-8")
    assert _has(tool.problems(), words), tool.problems()


def test_a_missing_part_a_wrong_guide_and_a_long_core_are_named(tool: ModuleType) -> None:
    file = tool.PLUGIN / "skills" / "adversarial-review" / "SKILL.md"
    text = file.read_text(encoding="utf-8")
    file.write_text(
        text.replace("## Failure and stopping", "## When it goes wrong").replace(
            "arf guide reviewing", "arf guide no-such-guide"
        ),
        encoding="utf-8",
    )
    found = tool.problems()
    assert _has(found, "the part '## Failure and stopping' is missing") and _has(
        found, "names the guide 'no-such-guide'"
    )
    file.write_text(text + "\n" * 500, encoding="utf-8")
    assert _has(tool.problems(), "SKILL.md has 500 lines or more")


def test_a_skill_gets_no_programs_no_powers_and_no_test_answers(tool: ModuleType) -> None:
    folder = tool.PLUGIN / "skills" / "experiment-design"
    (folder / "scripts").mkdir()
    (folder / "scripts" / "run.py").write_text("print(1)", encoding="utf-8")
    (folder / "hooks.json").write_text("{}", encoding="utf-8")
    (folder / "evals").mkdir()
    (folder / "link.md").symlink_to(folder / "SKILL.md")
    found = tool.problems()
    assert _has(found, "'scripts/run.py' is a link or a program") and _has(
        found, "'link.md' is a link or a program"
    )
    assert _has(found, "'hooks.json' would give the skill powers of its own")
    assert _has(found, "must not ship inside a skill")


def test_a_wrong_binding_and_a_power_in_an_agent_are_named(tool: ModuleType) -> None:
    red = tool.PLUGIN / "agents" / "red-team.md"
    text = red.read_text(encoding="utf-8")
    red.write_text(
        text.replace("  - arf:adversarial-review\n", "  - arf:experiment-design\n"), encoding="utf-8"
    )
    assert _has(tool.problems(), "agent red-team: preloads ['arf:experiment-design', 'arf:research-handoff']")
    red.write_text(
        text.replace("skills:\n", "permissionMode: bypassPermissions\nskills:\n"), encoding="utf-8"
    )
    assert _has(tool.problems(), "agent red-team: 'permissionMode' in the front matter")
    red.write_text(
        text.replace(
            "  - arf:adversarial-review\n",
            "  - arf:adversarial-review\n  - arf:academic-research-presentation\n",
        ),
        encoding="utf-8",
    )
    assert _has(tool.problems(), "preloads 'arf:academic-research-presentation', which is not in the plugin")
    red.write_text(text.replace("name: red-team", "name: blue-team"), encoding="utf-8")
    assert _has(tool.problems(), "agent red-team: the name in the file is 'blue-team'")


def test_an_unknown_skill_folder_a_missing_core_and_a_broken_catalog_are_named(tool: ModuleType) -> None:
    (tool.PLUGIN / "skills" / "smuggled").mkdir()
    assert _has(tool.problems(), "the skills on disk are")
    shutil.rmtree(tool.PLUGIN / "skills" / "smuggled")
    (tool.PLUGIN / "skills" / "research-handoff" / "SKILL.md").unlink()
    assert _has(tool.problems(), "research-handoff: no SKILL.md")
    tool.CATALOG.write_text("{ not json", encoding="utf-8")
    assert _has(tool.problems(), "skill-catalog.json is missing or cannot be read")
    tool.CATALOG.unlink()
    assert _has(tool.problems(), "skill-catalog.json is missing or cannot be read")


def test_the_handoff_forms_come_from_the_template_command(tmp_path: Path) -> None:
    import subprocess

    arf = [sys.executable, str(ROOT / "plugin" / "bin" / "arf")]
    order = subprocess.run(
        [*arf, "template", "work-order"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    report = subprocess.run(
        [*arf, "template", "return-report"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert order.stdout.startswith("# Work order") and "**Decided already, keep it**" in order.stdout
    assert report.stdout.startswith("# Return report") and "produced and self-checked" in report.stdout
    assert "Checks that are planned and not done" in report.stdout, (
        "a planned check is kept apart from a done one"
    )


def test_the_four_instruction_conflicts_stay_corrected() -> None:
    agents = ROOT / "plugin" / "agents"
    architecture = (agents / "architecture-team.md").read_text(encoding="utf-8")
    assert "In a review, a theory study and a qualitative study stage 3 has the protocol only" in architecture
    panel = (agents / "contribution-panel.md").read_text(encoding="utf-8")
    assert "Every claim in the manuscript must trace to a result in the record." not in panel
    assert "Do not ask a study that ran nothing for run records." in panel
    runs = (agents / "experiment-team.md").read_text(encoding="utf-8")
    assert "arf job run J1 --actual" not in runs, "the command of the older rules is gone from the first line"
    assert "a setup run has none" in runs and "may start at once" in runs
    skill = (ROOT / "plugin" / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8")
    assert (
        "Label every claim untested." not in skill
        and "Label every proposed claim untested or unproved." in skill
    )
    assert "keeps its sources" in (
        ROOT / "plugin" / "skills" / "research" / "assets" / "templates" / "blueprint.md"
    ).read_text(encoding="utf-8")
