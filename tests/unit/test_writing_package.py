"""The owner's writing package `academic-writing`, as it came on 2 Dec 2026 at 21:49 (version 0.7.1).

The package is the owner's, not the builder's. So the plugin holds it byte for byte, the writing team
preloads it, and the rules that ARF wrote for its own procedures are not laid on it. The hashes below were
taken from the files in the archive that the owner sent (SHA-256 of the archive:
5ad321ab59d7ea98ccb6eeb2fe1e851ded30fd1637ee09a754c5fea073757f77), before anything was copied.

Structure only: no test here shows that a writing team loaded the package or wrote by it.
"""

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from test_kernel import _start

from arf_kernel import guides
from arf_kernel.kernel import Kernel, KernelError

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "plugin" / "skills" / "academic-writing"
ARF = [sys.executable, str(ROOT / "plugin" / "bin" / "arf")]
AS_RECEIVED = {
    "SKILL.md": "5986935990e12bb9616e022fc66cdef3ecd8b20bedd571e955eb35938d9a8ecd",
    "agents/openai.yaml": "db4a8bca5ea162173e7ed061d098c0278a0f858dfdf4266b95b605967a90f481",
    "assets/icon.svg": "49315dda7125ec5fc77ef5f2b96126d8b2121c6e72944b4702972e90f321d3ee",
    "examples/local-revisions.md": "beee96a7f02d6b599c1e61f7f83995cc3b0e62945a856a7d2e31a2ed4c24103a",
    "examples/mathematical-revisions.md": "9259cab67b5a0c7994baf4fd0ff20010688665bb8688eea4d77ecbf6123859de",
    "examples/results-and-resources.md": "20d65a827f59cc74cedad21313316936e499339e9d258b94302c4a69192c5f80",
    "examples/section-revisions.md": "a97ff1c875ea62956d3a338eeb9521bc83abc20f5e972152566551a0f208ebf7",
    "references/academic-style.md": "18362c5342b420049057964cdcc764086588d9049750fde79ba0efdc6252fb9c",
    "references/evidence-and-numbers.md": "35642e75ce22028d8390a4f77d34b3d1d3746f4f9cf57704767d63b6600656ff",
    "references/mathematical-writing.md": "21a208640a63d8c9a10f8035fcd3456a23581e7fc81d251a5f53719c619e68c4",
    "references/revision-workflow.md": "977df26aebdd4cb6cdf4c664a40266ee9dafd1d4668edb3b29948d6f30d938ff",
    "references/section-and-display-design.md": "c259d14c882234db5f33b02f00b02c624df0719ecf08b45deb6ec97f264ad5ec",
    "templates/editing-responses.md": "7e2380bc7d30d9fbdb6f8dc34f85ca198c43a37fa7b7502383e623dfb1cf45be",
    "templates/manuscript-patterns.md": "8a2d378f9825408e74c5aad8b284bd39d08d80803895529a112ab9f39766f22c",
    "templates/working-ledger.md": "6630ae375e2ac93cc8ad1e4f444ba4ce65e68bef0620a5da4fdf9f6a973a72dc",
}
AGGREGATE = "a5bcdd792af8aec3f3bb0eb7629547e16bcb4cc5bcfc7b342669a339e17c8b6e"


def _arf(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*ARF, *args], cwd=cwd, capture_output=True, text=True, check=False)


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


# ---- the package is the owner's, unchanged ----------------------------------------------------------------


def test_the_plugin_holds_the_package_byte_for_byte() -> None:
    on_disk = {
        file.relative_to(PACKAGE).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in sorted(PACKAGE.rglob("*"))
        if file.is_file()
    }
    assert on_disk == AS_RECEIVED, (
        "the owner's package is kept as it came: no file more, none less, none changed"
    )
    module = _tool()
    assert module.aggregate(on_disk) == AGGREGATE == module.SKILLS["academic-writing"]["received"]


def test_the_checker_passes_it_without_the_house_parts() -> None:
    module = _tool()
    assert module.problems() == []
    text = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
    assert "## Purpose and boundaries" not in text, "the owner's package has its own parts, and keeps them"
    catalog = json.loads((ROOT / "plugin" / "skill-catalog.json").read_text(encoding="utf-8"))
    entry = catalog["skills"]["academic-writing"]
    assert entry["agents"] == ["writing-team"] and entry["sha256"] == AGGREGATE
    assert "owner" in entry["origin"] and "no licence text" in entry["licence"]
    assert sorted(catalog["expected_not_supplied"]) == ["academic-research-presentation"]


def test_a_changed_byte_is_named_even_after_the_catalog_was_written_again(tool: ModuleType) -> None:
    file = tool.PLUGIN / "skills" / "academic-writing" / "references" / "academic-style.md"
    file.write_text(file.read_text(encoding="utf-8").replace("moreover", "also"), encoding="utf-8")
    tool.CATALOG.write_text(json.dumps(tool.build(), indent=1) + "\n", encoding="utf-8")
    found = tool.problems()
    assert _has(found, "academic-writing: differs from the package as the owner sent it"), found
    extra = tool.PLUGIN / "skills" / "academic-writing" / "references" / "house-rules.md"
    file.write_text(
        (PACKAGE / "references" / "academic-style.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    extra.write_text("# Added by the builder\n", encoding="utf-8")
    tool.CATALOG.write_text(json.dumps(tool.build(), indent=1) + "\n", encoding="utf-8")
    assert _has(tool.problems(), "academic-writing: differs from the package as the owner sent it")


def test_the_file_of_the_other_host_is_let_in_and_nothing_else_is(tool: ModuleType) -> None:
    assert (PACKAGE / "agents" / "openai.yaml").is_file(), (
        "it came with the package; it is settings, not an agent"
    )
    assert tool.problems() == []
    (tool.PLUGIN / "skills" / "academic-writing" / "agents" / "helper.md").write_text("x", encoding="utf-8")
    assert _has(tool.problems(), "academic-writing: 'agents' may hold only openai.yaml")
    shutil.rmtree(tool.PLUGIN / "skills" / "academic-writing" / "agents")
    (tool.PLUGIN / "skills" / "academic-writing" / "agents").write_text(
        "a file, not a folder", encoding="utf-8"
    )
    assert _has(tool.problems(), "academic-writing: 'agents' may hold only openai.yaml")
    (tool.PLUGIN / "skills" / "academic-writing" / "agents").unlink()
    own = tool.PLUGIN / "skills" / "experiment-design" / "agents"
    own.mkdir()
    (own / "openai.yaml").write_text("interface: {}\n", encoding="utf-8")
    assert _has(tool.problems(), "experiment-design: 'agents' would give the skill powers of its own"), (
        "the allowance is for a package that came from the owner, not for ARF's own procedures"
    )


def test_a_picture_that_can_act_is_refused(tool: ModuleType) -> None:
    icon = tool.PLUGIN / "skills" / "academic-writing" / "assets" / "icon.svg"
    for bad in ("<script>fetch('x')</script>", '<a href="https://example.org">x</a>', '<rect onload="x()"/>'):
        icon.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{bad}</svg>', encoding="utf-8")
        assert _has(tool.problems(), "academic-writing: 'assets/icon.svg' is a picture that can act"), bad


# ---- its links -------------------------------------------------------------------------------------------


def test_every_link_and_every_heading_link_in_a_bundled_skill_resolves(tool: ModuleType) -> None:
    assert tool.problems() == []
    folder = tool.PLUGIN / "skills" / "academic-writing"
    (folder / "references" / "mathematical-writing.md").rename(folder / "references" / "maths.md")
    found = tool.problems()
    assert _has(found, "'SKILL.md' links to 'references/mathematical-writing.md', which is not in the skill")
    (folder / "references" / "maths.md").rename(folder / "references" / "mathematical-writing.md")
    style = folder / "references" / "academic-style.md"
    style.write_text(
        style.read_text(encoding="utf-8").replace("## Source basis", "## Sources"), encoding="utf-8"
    )
    assert _has(tool.problems(), "'references/academic-style.md' links to the heading '#source-basis'")


def test_a_link_out_of_the_skill_folder_is_refused(tool: ModuleType) -> None:
    own = tool.PLUGIN / "skills" / "experiment-design" / "SKILL.md"
    assert (own.parent / ".." / ".." / ".claude-plugin" / "plugin.json").is_file(), "the target exists"
    text = own.read_text(encoding="utf-8")
    own.write_text(text + "\nSee [the plugin](../../.claude-plugin/plugin.json).\n", encoding="utf-8")
    assert _has(tool.problems(), "links to '../../.claude-plugin/plugin.json', which is not in the skill")
    own.write_text(text + "\nSee [the lead's skill](../research/SKILL.md).\n", encoding="utf-8")
    assert _has(tool.problems(), "links to '../research/SKILL.md', which is not in the skill"), (
        "a skill is complete in its own folder: it does not lean on a file of another skill"
    )


def test_the_heading_names_follow_the_usual_rule() -> None:
    module = _tool()
    assert module.slug("Use precise, measured language") == "use-precise-measured-language"
    assert module.slug("Choose voice and tense by function") == "choose-voice-and-tense-by-function"
    assert module.slug("1. Shorten a sentence") == "1-shorten-a-sentence"


# ---- the writing team --------------------------------------------------------------------------------------


def test_the_writing_team_preloads_the_package_and_knows_its_rank() -> None:
    module = _tool()
    seen = module.agents()["writing-team"]["fields"]
    assert sorted(seen["skills"]) == ["arf:academic-writing", "arf:research-handoff"]
    text = (ROOT / "plugin" / "agents" / "writing-team.md").read_text(encoding="utf-8")
    assert "If you do not see the text of a procedure above" in text and "arf writing procedure" in text
    order = [text.index("1. **The record decides what the paper says.**")]
    order.append(text.index("2. **`arf guide paper-writing` decides what a paper holds"))
    order.append(text.index("3. **`arf:academic-writing` decides how the text is written"))
    assert order == sorted(order), "the record first, then ARF's guide, then the owner's package"
    assert 'Where the package says "the user"' in text
    assert "not part of this version" in text and "`academic-research-presentation`" in text
    assert "`academic-writing` and `academic-research-presentation` are not part" not in text
    assert "Use short sentences" not in text, "the package says that sentence length is a signal, not a rule"


def test_no_other_agent_preloads_the_writing_package_and_the_missing_one_is_refused(tool: ModuleType) -> None:
    for name, data in tool.agents().items():
        if name != "writing-team":
            assert "arf:academic-writing" not in (data["fields"].get("skills") or []), name
    writer = tool.PLUGIN / "agents" / "writing-team.md"
    text = writer.read_text(encoding="utf-8")
    writer.write_text(
        text.replace(
            "  - arf:academic-writing\n", "  - arf:academic-writing\n  - arf:academic-research-presentation\n"
        ),
        encoding="utf-8",
    )
    assert _has(tool.problems(), "preloads 'arf:academic-research-presentation', which is not in the plugin")
    writer.write_text(text.replace("  - arf:academic-writing\n", ""), encoding="utf-8")
    assert _has(tool.problems(), "agent writing-team: preloads ['arf:research-handoff']")


def test_the_lead_knows_which_team_has_the_package() -> None:
    lead = (ROOT / "plugin" / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8")
    assert "`arf:academic-writing` (writing team" in lead
    assert "`academic-research-presentation`" in lead and "is not in this version" in lead


# ---- the kernel hands the files out ----------------------------------------------------------------------


def test_every_text_file_of_the_package_has_a_name() -> None:
    files = {file for file, _ in guides.WRITING.values()}
    on_disk = {p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.md")}
    assert files == on_disk and len(guides.WRITING) == 13
    assert next(iter(guides.WRITING)) == "procedure" and guides.WRITING["procedure"][0] == "SKILL.md"
    for name, (file, what) in guides.WRITING.items():
        assert guides.writing(name) == (PACKAGE / file).read_text(encoding="utf-8").rstrip(), name
        assert what.endswith(".") and len(what) > 20, name


def test_the_command_lists_and_prints_the_files(tmp_path: Path) -> None:
    listed = _arf("writing", cwd=tmp_path)
    assert listed.returncode == 0
    for name in guides.WRITING:
        assert f"  {name} " in listed.stdout, name
    assert "arf writing NAME" in listed.stdout and "the owner's package" in listed.stdout
    one = _arf("writing", "evidence-and-numbers", cwd=tmp_path)
    assert one.returncode == 0 and one.stdout.startswith("# Evidence, comparisons, and numerical consistency")
    core = _arf("writing", "procedure", cwd=tmp_path)
    assert core.stdout.startswith("---\nname: academic-writing") and "## Working procedure" in core.stdout
    wrong = _arf("writing", "no-such-file", cwd=tmp_path)
    assert wrong.returncode != 0 and "no-such-file" in wrong.stderr
    with pytest.raises(KernelError, match="there is no file 'x' in the writing package"):
        guides.writing("x")


def test_the_record_notes_which_file_the_writing_team_was_given(tmp_path: Path) -> None:
    k = _start(tmp_path)
    assert _arf("--as", "writing-team", "writing", "academic-style", cwd=tmp_path).returncode == 0
    used = Kernel.open(tmp_path).state().skills_used
    assert used["arf-writing:academic-style"]["sha256"] == guides.writing_sha256("academic-style")
    assert used["arf-writing:academic-style"]["commit"].startswith("arf-")
    events = len(Kernel.open(tmp_path).store)
    _arf("--as", "writing-team", "writing", "academic-style", cwd=tmp_path)
    assert len(Kernel.open(tmp_path).store) == events, "the same text is noted once"
    _arf("writing", cwd=tmp_path)
    assert len(Kernel.open(tmp_path).store) == events, "the list is not a use"
    k.pause()
    paused = _arf("--as", "writing-team", "writing", "working-ledger", cwd=tmp_path)
    assert paused.returncode == 0 and paused.stdout.startswith("# Optional working ledger"), (
        "a file of the package can be read in a paused study"
    )


def test_a_file_can_be_read_in_a_study_whose_record_cannot_be_opened(tmp_path: Path) -> None:
    _start(tmp_path)
    (tmp_path / ".arf" / "record.db").write_bytes(b"not a record")
    out = _arf("--as", "writing-team", "writing", "revision-workflow", cwd=tmp_path)
    assert out.returncode == 0 and out.stdout.startswith("# Revision workflow and continuity"), out.stderr


def test_a_record_that_fails_its_check_still_lets_a_file_and_a_guide_be_read(tmp_path: Path) -> None:
    import sqlite3

    _start(tmp_path)
    db = sqlite3.connect(tmp_path / ".arf" / "record.db", isolation_level=None)
    db.execute("DROP TRIGGER events_no_delete")
    db.execute("DELETE FROM events WHERE seq = 2")
    db.close()
    with pytest.raises(KernelError, match="fails verification"):
        Kernel.open(tmp_path).state()
    out = _arf("--as", "writing-team", "writing", "academic-style", cwd=tmp_path)
    assert out.returncode == 0 and out.stdout.startswith("# Clear academic prose"), out.stderr
    guide = _arf("--as", "writing-team", "guide", "paper-writing", cwd=tmp_path)
    assert guide.returncode == 0 and guide.stdout.startswith("# Writing the paper"), guide.stderr


def test_a_missing_package_is_said_plainly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    skill = tmp_path / "skills" / "research"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("x", encoding="utf-8")
    monkeypatch.setenv("ARF_SKILL_DIR", str(skill))
    with pytest.raises(KernelError, match="the writing package is not beside the research skill"):
        guides.writing("procedure")


def test_the_guide_list_names_the_writing_command() -> None:
    assert "arf writing" in guides.listing()
