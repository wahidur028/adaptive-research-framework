"""The Claude Code plugin folder: complete, in step with the kernel, and able to run by itself.

These tests check the files. They do not run Claude Code. Whether the host loads the plugin and
calls the hook is checked at first use on Claude Code.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from arf_kernel import spec

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugin"


def test_the_manifest_names_the_plugin_and_avoids_reserved_names() -> None:
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "arf"
    assert not any(word in manifest["name"] for word in ("claude", "anthropic"))


def test_the_kernel_copy_in_the_plugin_is_identical_to_the_source() -> None:
    src, lib = ROOT / "src" / "arf_kernel", PLUGIN / "lib" / "arf_kernel"
    names = sorted(p.name for p in src.glob("*.py"))
    assert names == sorted(p.name for p in lib.glob("*.py")), "run tools/build_plugin.py"
    for name in names:
        assert (src / name).read_bytes() == (lib / name).read_bytes(), (
            f"{name} differs: run tools/build_plugin.py"
        )


def test_the_hook_file_asks_the_guard_before_every_tool_and_fails_closed() -> None:
    config = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    (entry,) = config["hooks"]["PreToolUse"]
    assert "matcher" not in entry  # no matcher: every tool
    (hook,) = entry["hooks"]
    assert hook["type"] == "command" and hook["onFailure"] == "block"
    assert hook["args"] == ["${CLAUDE_PLUGIN_ROOT}/bin/arf", "guard"]


def test_every_review_role_of_the_stage_machine_has_a_sub_agent() -> None:
    agents = {p.stem for p in (PLUGIN / "agents").glob("*.md")}
    assert set(spec.ROLES) <= agents
    for path in (PLUGIN / "agents").glob("*.md"):
        head = path.read_text(encoding="utf-8").split("---")[1]
        assert f"name: {path.stem}" in head and "description:" in head


def test_the_skill_names_every_artifact_kind_and_every_researcher_command() -> None:
    skill = (PLUGIN / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: research\n")
    for name, stages in spec.PROFILES.items():
        assert f"`{name}`" in skill, name
        for stage in stages:
            for kind in stage["artifacts"]:
                assert f"`{kind}`" in skill, kind
    for command in spec.USER_COMMANDS:
        assert f"`{command}`" in skill, command


def test_the_skill_covers_the_parts_of_the_owners_package_that_agents_must_follow() -> None:
    skill = (PLUGIN / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8").lower()
    for branch in spec.DESIGN_BRANCHES:
        assert branch in skill, branch
    for mode in {m for modes in spec.EXECUTION_MODES.values() for m in modes}:
        assert mode.lower() in skill, mode
    for outcome in spec.CLOSE_OUTCOMES:
        assert outcome.lower() in skill, outcome
    for must in (
        "arf exposure template",
        "arf job cancel",
        "arf job settle",
        "untested",
        "github",
        "interview",
    ):
        assert must in skill, must


def test_the_launcher_runs_from_the_plugin_folder_alone(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    arf = [sys.executable, str(PLUGIN / "bin" / "arf")]
    assert (
        subprocess.run(
            [*arf, "init", "demo"], cwd=tmp_path, env=env, capture_output=True, check=False
        ).returncode
        == 0
    )
    hook = {"cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": "main.py"}}
    out = subprocess.run(
        [*arf, "guard"],
        cwd=tmp_path,
        env=env,
        input=json.dumps(hook),
        capture_output=True,
        text=True,
        check=False,
    )
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_the_release_files_agree_with_each_other() -> None:
    root = PLUGIN.parent
    done = subprocess.run(
        [sys.executable, str(root / "tools" / "release_check.py"), "--static"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout
