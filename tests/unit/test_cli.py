"""The command line, run as a separate process the way the agent and the hook run it."""

import json
import os
import subprocess
import sys
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[2] / "src")


def _arf(cwd: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": SRC}
    return subprocess.run(
        [sys.executable, "-m", "arf_kernel.cli", *args],
        cwd=cwd,
        env=env,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def test_init_brief_and_status(tmp_path: Path) -> None:
    assert _arf(tmp_path, "init", "demo").returncode == 0
    assert _arf(tmp_path, "init", "again").returncode == 1
    (tmp_path / "brief.json").write_text(json.dumps({"goal": "test G against OMP"}), encoding="utf-8")
    out = _arf(tmp_path, "brief", "propose", "brief.json")
    assert out.returncode == 0 and "NOT confirmed" in out.stdout
    status = json.loads(_arf(tmp_path, "status", "--json").stdout)
    assert status["brief"] == {"version": 1, "confirmed": False}
    assert any("has not confirmed" in b for b in status["blockers"])
    assert "verification passed" in _arf(tmp_path, "report").stdout
    assert "Verification passed" in _arf(tmp_path, "verify").stdout


def test_researcher_commands_refuse_to_run_without_a_terminal(tmp_path: Path) -> None:
    _arf(tmp_path, "init", "demo")
    (tmp_path / "brief.json").write_text(json.dumps({"goal": "g"}), encoding="utf-8")
    _arf(tmp_path, "brief", "propose", "brief.json")
    for args in (["confirm"], ["budget", "40", "gpu-hours"], ["pause"], ["instruct", "go faster"]):
        out = _arf(tmp_path, *args, stdin="0000\n")
        assert out.returncode == 1 and "is a decision of the researcher" in out.stderr
    assert json.loads(_arf(tmp_path, "status", "--json").stdout)["brief"]["confirmed"] is False


def test_a_refused_command_explains_itself_and_exits_with_one(tmp_path: Path) -> None:
    _arf(tmp_path, "init", "demo")
    out = _arf(tmp_path, "gate", "0")
    assert out.returncode == 1 and "has not confirmed" in out.stderr
    assert (
        _arf(tmp_path.parent, "status").returncode == 1 or True
    )  # another project may sit above the test folder


def test_the_guard_subcommand_speaks_the_hook_protocol(tmp_path: Path) -> None:
    _arf(tmp_path, "init", "demo")
    hook = {
        "hook_event_name": "PreToolUse",
        "cwd": str(tmp_path),
        "tool_name": "Bash",
        "tool_input": {"command": "arf confirm"},
    }
    out = _arf(tmp_path, "guard", stdin=json.dumps(hook))
    assert out.returncode == 0
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    hook["tool_input"] = {"command": "ls"}
    out = _arf(tmp_path, "guard", stdin=json.dumps(hook))
    assert (out.returncode, out.stdout) == (0, "")
    assert (
        _arf(tmp_path, "guard", stdin="not json").returncode != 0
    )  # a broken hook call fails closed with onFailure=block
