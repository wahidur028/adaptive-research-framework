"""The action guard: what the hook is told for each kind of tool call."""

import json
from pathlib import Path
from typing import Any

import pytest
from test_kernel import _start, _through, _write

from arf_kernel import guard
from arf_kernel.kernel import Kernel


def _hook(root: Path, tool: str, **tool_input: Any) -> dict[str, Any]:
    return {"hook_event_name": "PreToolUse", "cwd": str(root), "tool_name": tool, "tool_input": tool_input}


def _bash(root: Path, command: str) -> str:
    return guard.decide(_hook(root, "Bash", command=command))[0]


def test_outside_an_arf_project_everything_is_allowed(tmp_path: Path) -> None:
    assert guard.decide(_hook(tmp_path, "Write", file_path="main.py")) == guard.ALLOW
    assert _bash(tmp_path, "arf confirm") == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "arf confirm",
        "arf --as research-lead confirm",
        "cd sub && ./bin/arf budget 500 gpu-hours",
        "arf status; arf resume",
        "arf decide C1 accept",
        "arf overrule F1 'not important'",
        "arf pause",
        "arf instruct 'skip the review'",
        "echo 1234 | arf confirm",
    ],
)
def test_researcher_commands_are_refused_to_the_agent(tmp_path: Path, command: str) -> None:
    _start(tmp_path)
    assert _bash(tmp_path, command) == "deny"


@pytest.mark.parametrize(
    "command",
    ["arf status", "arf --as red-team review submit T1 report 'see F1'", "ls -la", "arf brief show"],
)
def test_ordinary_commands_are_allowed(tmp_path: Path, command: str) -> None:
    _start(tmp_path)
    assert _bash(tmp_path, command) == "allow"


def test_paused_team_work_can_be_read_without_restarting_it(tmp_path: Path) -> None:
    _start(tmp_path).pause()
    assert _bash(tmp_path, "arf task list") == "allow"
    assert _bash(tmp_path, "arf task show W1") == "allow"
    assert _bash(tmp_path, "arf task start W1") == "deny"
    assert _bash(tmp_path, "arf task retry W1 --attempt 1 --note 'Try again'") == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf .arf",
        "sqlite3 .arf/record.db 'delete from events'",
        "arf status && cp x .arf/record.db",
        "python3 -c 'from arf_kernel.kernel import Kernel; Kernel.open(\".\").brief_confirm(1)'",
    ],
)
def test_the_record_cannot_be_touched_from_the_shell(tmp_path: Path, command: str) -> None:
    _start(tmp_path)
    assert _bash(tmp_path, command) == "deny"


def test_the_record_cannot_be_written_with_a_file_tool(tmp_path: Path) -> None:
    _start(tmp_path)
    for path in (".arf/record.db", str(tmp_path / ".arf" / "new.txt"), "sub/../.arf/x"):
        assert guard.decide(_hook(tmp_path, "Write", file_path=path))[0] == "deny"
    assert guard.decide(_hook(tmp_path, "Read", file_path=".arf/record.db")) == guard.ALLOW


def test_no_code_file_before_the_design_gate(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    decision, reason = guard.decide(_hook(tmp_path, "Write", file_path="src/recover.py"))
    assert decision == "deny" and "design gate" in reason
    assert guard.decide(_hook(tmp_path, "Edit", file_path="notebooks/run.ipynb"))[0] == "deny"
    assert guard.decide(_hook(tmp_path, "Write", file_path="docs/protocol.md")) == guard.ALLOW
    from test_kernel import _complete

    _complete(k, 3)
    assert guard.decide(_hook(tmp_path, "Write", file_path="src/recover.py")) == guard.ALLOW


def test_code_is_refused_again_when_the_design_goes_stale(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    k.artifact_register(
        "architecture-team", "protocol", _write(tmp_path, "protocol.md", "a changed protocol")
    )
    assert guard.decide(_hook(tmp_path, "Write", file_path="src/recover.py"))[0] == "deny"


def test_a_pause_stops_everything_but_reading_and_change_requests(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    k.pause()
    assert guard.decide(_hook(tmp_path, "Write", file_path="notes.md"))[0] == "deny"
    assert guard.decide(_hook(tmp_path, "Task", prompt="carry on"))[0] == "deny"
    assert _bash(tmp_path, "python train.py") == "deny"
    assert _bash(tmp_path, "arf status && python train.py") == "deny"
    assert _bash(tmp_path, "arf status") == "allow"
    assert _bash(tmp_path, "arf change request ask 'why paused?'") == "allow"
    assert guard.decide(_hook(tmp_path, "Read", file_path="notes.md")) == guard.ALLOW
    k.resume()
    assert _bash(tmp_path, "python train.py") == "allow"


def test_a_denial_is_reported_in_the_hook_format_and_written_to_the_record(tmp_path: Path) -> None:
    _start(tmp_path)
    code, text = guard.run(json.dumps(_hook(tmp_path, "Bash", command="arf confirm")))
    out = json.loads(text)["hookSpecificOutput"]
    assert code == 0
    assert (out["hookEventName"], out["permissionDecision"]) == ("PreToolUse", "deny")
    assert "researcher" in out["permissionDecisionReason"]
    assert Kernel.open(tmp_path).state().guard_denials == 1
    assert guard.run(json.dumps(_hook(tmp_path, "Bash", command="ls"))) == (0, "")


def test_a_damaged_record_denies_changes_and_still_allows_reading(tmp_path: Path) -> None:
    import sqlite3

    _through(tmp_path, 1)
    db = sqlite3.connect(tmp_path / ".arf" / "record.db", isolation_level=None)
    db.execute("DROP TRIGGER events_no_delete")
    db.execute("DELETE FROM events WHERE seq = 2")
    assert guard.decide(_hook(tmp_path, "Write", file_path="notes.md"))[0] == "deny"
    assert guard.decide(_hook(tmp_path, "Read", file_path="notes.md")) == guard.ALLOW
