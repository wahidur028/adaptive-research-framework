"""Session binding and ordered diagnostics for isolated Claude Code workers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from arf_kernel.routing import claude

Json = dict[str, Any]
MODEL = "claude-sonnet-4-6"


def stream(path: Path) -> list[Json]:
    sid = str(uuid4())
    cmd = str(uuid4())

    def event(kind: str, **fields: Any) -> Json:
        return dict(type=kind, session_id=sid, uuid=str(uuid4()), **fields)

    def state(phase: str) -> Json:
        return event("command_lifecycle", command_uuid=cmd, state=phase, written_at="2026-12-04T00:21:00Z")

    return [
        state("queued"),
        state("started"),
        event(
            "system",
            subtype="init",
            cwd=str(path),
            apiKeySource="none",
            model=MODEL,
            permissionMode="dontAsk",
            tools=["StructuredOutput"],
            plugins=[],
            skills=[],
            mcp_servers=[],
        ),
        event(
            "system",
            subtype="thinking_tokens",
            estimated_tokens=9,
            estimated_tokens_delta=3,
            user_message_uuid=cmd,
        ),
        event(
            "assistant",
            parent_tool_use_id=None,
            message={
                "model": MODEL,
                "content": [{"type": "tool_use", "id": "reply", "name": "StructuredOutput"}],
            },
        ),
        event(
            "user",
            parent_tool_use_id=None,
            message={
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "reply", "content": "ok"}],
            },
        ),
        event("rate_limit_event", rate_limit_info={"status": "allowed"}),
        event(
            "result",
            subtype="success",
            is_error=False,
            modelUsage={MODEL: {}},
            structured_output={"kind": "answer", "name": "", "arguments": "{}", "text": "checked"},
        ),
        state("completed"),
    ]


def parse(path: Path, events: list[Json], sid: str) -> tuple[Json, str]:
    raw = "\n".join(json.dumps(e) for e in events).encode()
    return claude._response(raw, "sonnet", path, failed=False, expected_session=sid)


def startup(sid: str) -> Json:
    return dict(
        type="system",
        subtype="ui_invalidate",
        session_id=sid,
        uuid=str(uuid4()),
        event="ui.render",
        written_at="2026-12-13T00:21:00Z",
    )


@pytest.mark.parametrize("pos", [0, 1, 2, 4])
def test_ui_invalidate_does_not_supply_identity_or_a_result(tmp_path: Path, pos: int) -> None:
    rows = stream(tmp_path)
    init = rows[2]
    assistant, user, rate, result = rows[4:8]
    sid = init["session_id"]
    notice = startup(sid)
    result["terminal_reason"] = "completed"
    events = [init, assistant, user, rate, result]
    events.insert(pos, notice)
    reply, identity = parse(tmp_path, events, sid)
    assert reply == result["structured_output"] and identity == MODEL
    for bad in (
        [notice],
        [notice, assistant, user, rate, result],
        [notice, init, result],
        [notice, init, assistant, user, rate],
        events + [notice],
        [notice, dict(init, tools=["Bash"]), assistant, result],
        [notice, init, assistant, user, rate, dict(result, permission_denials=[{}])],
    ):
        with pytest.raises(claude.ClaudeWorkerError):
            parse(tmp_path, bad, sid)
    with pytest.raises(claude.ClaudeWorkerError, match="different session ID"):
        parse(tmp_path, events, str(uuid4()))


@pytest.mark.parametrize(
    "change",
    [
        {"tag": "settings_not_in_effect"},
        {"tag": "managed_hooks_not_loaded"},
        {"subtype": "informational"},
        {"event": "ui.press"},
        {"event": "private-action"},
        {"event": {}},
        {"written_at": False},
        {"written_at": []},
        {"tool_use_id": "private-tool"},
        {"prevent_continuation": True},
        {"prevent_continuation": 0},
        {"level": "error"},
        {"content": {}},
        {"uuid": ""},
        {"session_id": None},
        {"session_id": "private-id"},
        {"agent_id": "agent"},
        {"subtype": "permission_denied"},
        {"subtype": "hook_response"},
        {"structured_output": {}},
        {"permission_denials": ["private"]},
    ],
)
def test_unsafe_or_unbound_ui_invalidate_stops_approval(tmp_path: Path, change: Json) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    notice = startup(sid)
    notice.update(change)
    with pytest.raises(claude.ClaudeWorkerError) as error:
        parse(tmp_path, [notice, rows[2], *rows[4:8]], sid)
    assert "private" not in str(error.value) and sid not in str(error.value)


def test_print_session_lifecycle_metadata_cannot_replace_initialization_or_result(tmp_path: Path) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    for variant in (rows, rows[1:], rows[1:-1], rows[2:-1]):
        result, model = parse(tmp_path, variant, sid)
        assert result["text"] == "checked" and model == MODEL
    for bad in (
        rows[:2],
        rows[:2] + rows[3:],
        rows[:4] + rows[5:],
        rows[:-2] + rows[-1:],
        rows[:3] + rows[2:],
        rows + rows[-2:],
    ):
        with pytest.raises(claude.ClaudeWorkerError):
            parse(tmp_path, bad, sid)


@pytest.mark.parametrize("pos", range(9))
@pytest.mark.parametrize("missing", [True, False])
def test_each_frame_must_match_the_requested_session(tmp_path: Path, pos: int, missing: bool) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    if missing:
        del rows[pos]["session_id"]
    else:
        rows[pos]["session_id"] = "secret-other-session"
    with pytest.raises(
        claude.ClaudeWorkerError, match="missing session ID" if missing else "different session ID"
    ) as problem:
        parse(tmp_path, rows, sid)
    assert sid not in str(problem.value) and "secret-other-session" not in str(problem.value)


@pytest.mark.parametrize(
    "change",
    [
        {"state": "cancelled"},
        {"state": "discarded"},
        {"state": "queued"},
        {"state": "started"},
        {"command_uuid": "unrelated"},
        {"tool_use_id": "untrusted"},
        {"content": "hidden"},
        {"parent_tool_use_id": "child"},
        {"agent_id": "other"},
        {"error": True},
    ],
)
def test_invalid_command_tail_voids_the_whole_response(tmp_path: Path, change: Json) -> None:
    rows = stream(tmp_path)
    rows[-1].update(change)
    with pytest.raises(claude.ClaudeWorkerError):
        parse(tmp_path, rows, rows[2]["session_id"])


@pytest.mark.parametrize(
    "metadata",
    [
        {"subtype": "hook_started"},
        {"subtype": "hook_progress"},
        {"subtype": "task_started"},
        {"subtype": "commands_changed", "commands": [{"name": "other"}]},
        {"subtype": "thinking_tokens", "estimated_tokens": 1, "estimated_tokens_delta": True},
        {
            "subtype": "thinking_tokens",
            "estimated_tokens": 1,
            "estimated_tokens_delta": 1,
            "action": "hidden",
        },
        {"subtype": "untrusted-secret-label"},
    ],
)
def test_unrecognized_metadata_does_not_authorize_work(tmp_path: Path, metadata: Json) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    for pos in (0, 3, 8):
        with pytest.raises(claude.ClaudeWorkerError) as info:
            parse(tmp_path, rows[:pos] + [dict(type="system", session_id=sid, **metadata)] + rows[pos:], sid)
        assert "untrusted-secret-label" not in str(info.value)


def informational(sid: str) -> Json:
    return dict(
        type="system",
        subtype="informational",
        level="notice",
        uuid=str(uuid4()),
        session_id=sid,
        content="private status",
    )


@pytest.mark.parametrize("level", ["info", "notice", "suggestion"])
def test_display_notice_is_inert_only_between_init_and_result(tmp_path: Path, level: str) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    note = dict(informational(sid), level=level)
    progress = dict(rows[3], written_at="2026-12-13T05:59:00Z")
    expected = parse(tmp_path, rows, sid)
    for pos in (3, 4, 5, 7):
        assert parse(tmp_path, rows[:pos] + [note, progress] + rows[pos:], sid) == expected
    for bad in (
        [note, *rows],
        [*rows, note],
        [*rows[:7], note],
        [*rows[:4], note, *rows[5:]],
        [rows[2], note, rows[4], dict(rows[7], stop_reason="refusal")],
        [rows[2], note, rows[4], dict(rows[7], permission_denials=[{}])],
        [rows[2], note, rows[4], dict(rows[7], structured_output=None)],
        [rows[2], note, dict(rows[4], message=dict(rows[4]["message"], stop_reason="refusal")), rows[7]],
        [rows[2], note, dict(progress, written_at={}), rows[4], rows[7]],
        [rows[2], note, rows[4], dict(rows[6], rate_limit_info={"status": "rejected"}), rows[7]],
    ):
        with pytest.raises(claude.ClaudeWorkerError):
            parse(tmp_path, bad, sid)


@pytest.mark.parametrize(
    "change",
    [
        {"session_id": "private-id"},
        {"session_id": ""},
        {"uuid": ""},
        {"written_at": {}},
        {"level": "warning"},
        {"level": "error"},
        {"level": None},
        {"content": ""},
        {"content": False},
        {"content": "PostToolUse:Tool says: private response"},
        {"content": "Safeguards interrupted a private generation."},
        {"content": "Permission denied."},
        {"content": "Model fallback."},
        {"prevent_continuation": True},
        {"prevent_continuation": 0},
        {"tool_use_id": "private"},
        {"tag": "settings_not_in_effect"},
        {"tag": "managed_hooks_not_loaded"},
        {"tag": "managed_mcp_arrived"},
        {"tag": "hook_no_verdict"},
        {"tag": "private-tag"},
        {"tag": []},
        {"structured_output": {}},
        {"permission_denials": []},
        {"agent_id": "private"},
        {"error": True},
    ],
)
def test_blocking_or_malformed_notices_never_supply_a_result(tmp_path: Path, change: Json) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    event = informational(sid)
    event.update(change)
    with pytest.raises(claude.ClaudeWorkerError) as error:
        parse(tmp_path, [*rows[:5], event, *rows[5:]], sid)
    assert sid not in str(error.value) and "private" not in str(error.value)


@pytest.mark.parametrize(
    ("block", "reason"),
    [
        ({"type": "tool_use", "name": "echo_check", "input": {"value": "private"}}, "echo_check directly"),
        ({"type": "tool_use", "name": "Bash"}, "Native tool request blocked"),
        ({"type": "tool_use", "name": "private"}, "Native tool request blocked"),
        ({"type": "server_tool_use", "name": "private"}, "Server or MCP"),
        ({"type": "mcp_tool_use", "name": "private"}, "Server or MCP"),
        ({"type": "fallback"}, "model fallback"),
        ({"type": "private"}, "Unsupported assistant content"),
        ("private", "Invalid content format"),
    ],
)
def test_later_structured_output_cannot_override_untrusted_assistant_block(
    tmp_path: Path, block: Any, reason: str
) -> None:
    rows = stream(tmp_path)
    sid = rows[2]["session_id"]
    bad = dict(rows[4], message={"model": MODEL, "content": [{"type": "text"}, block]})
    with pytest.raises(claude.ClaudeWorkerError, match=reason) as error:
        parse(tmp_path, [*rows[:4], bad, *rows[4:]], sid)
    assert "assistant block 2" in str(error.value)
    assert sid not in str(error.value) and "private" not in str(error.value)
