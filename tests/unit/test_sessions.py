"""The conversation on the page and the live test (owner request of 30 Nov 2026).

These tests use a stand-in for the `claude` program. They show that the page's own plumbing works:
it starts a session, reads its lines, and judges the record afterwards. They do NOT show what the
real Claude Code does. Only the live test on a signed-in machine shows that.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from test_kernel import BRIEF
from test_web import PORT, _get, _post

from arf_kernel import home, sessions, web
from arf_kernel.kernel import Kernel

ROOT = Path(__file__).resolve().parents[2]
FAKE = str(ROOT / "tests" / "fakes" / "claude")
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")


@pytest.fixture(autouse=True)
def _fake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_ARF", str(ROOT / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")


def _app() -> tuple[web.App, dict[str, str]]:
    app = web.App(PORT, claude=FAKE)
    status, headers, _ = app.handle(
        "GET", f"/login?key={app.login_key()}", {"Host": f"127.0.0.1:{PORT}"}, b""
    )
    assert status == 303
    return app, {"Host": f"127.0.0.1:{PORT}", "Cookie": headers["Set-Cookie"].split(";")[0],
                 "Origin": f"http://127.0.0.1:{PORT}", "Content-Type": "application/json"}  # fmt: skip


def _wait(read: Any, done: Any, seconds: float = 60) -> Any:
    end = time.time() + seconds
    while time.time() < end:
        seen = read()
        if done(seen):
            return seen
        time.sleep(0.1)
    raise AssertionError(f"still waiting after {seconds} s: {read()}")


def _study(tmp_path: Path) -> Kernel:
    k = Kernel.create(tmp_path, "demo")
    k.brief_propose("research-lead", BRIEF)
    home.remember(tmp_path)
    return k


# ---- reading what Claude Code prints ------------------------------------------------------------------


def test_the_lines_of_a_session_become_plain_entries() -> None:
    init = {"type": "system", "subtype": "init", "session_id": "abc"}
    said = {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
        {"type": "text", "text": "What do you want to learn?"},
        {"type": "tool_use", "name": "Write", "input": {"file_path": "/x/brief.json", "content": "{}"}},
        {"type": "tool_use", "name": "Read", "input": {"file_path": "/x/notes.md"}},
        {"type": "tool_use", "name": "Task", "input": {"subagent_type": "arf:red-team", "description": "attack the idea"}}]}}  # fmt: skip
    team = {
        "type": "assistant",
        "parent_tool_use_id": "toolu_1",
        "message": {"content": [{"type": "text", "text": "No baseline."}]},
    }
    warn = {"type": "system", "subtype": "informational", "level": "warning", "content": "Hooks not running"}
    end = {"type": "result", "is_error": False, "result": "done", "session_id": "abc"}
    got = [
        e for line in (init, said, team, warn, end, {"type": "active_goal"}) for e in sessions.entries(line)
    ]
    assert got == [
        {"who": "session", "text": "abc"},
        {"who": "lead", "text": "What do you want to learn?"},
        {"who": "work", "text": "The lead writes the file brief.json"},
        {"who": "work", "text": "The lead assigns Red team a task (attack the idea)"},
        {"who": "team", "text": "No baseline."},
        {"who": "note", "text": "Claude Code says: Hooks not running"},
        {"who": "end", "text": ""},
    ]
    assert sessions.entries({"type": "result", "is_error": True, "result": "Authentication error · x"}) == [
        {"who": "note", "text": sessions.NOT_SIGNED_IN}, {"who": "end", "text": ""}]  # fmt: skip


def test_the_tool_list_of_a_page_session_names_the_arf_commands_and_no_open_shell() -> None:
    """The list is ours. Claude Code adds its own read-only commands (the lead ran `ls` on 1 Dec 2026)."""
    command = sessions.command("claude", None)
    allowed = command[command.index("--allowedTools") + 1 :]
    assert (
        "Bash(arf:*)" in allowed and "Bash" not in allowed and "--dangerously-skip-permissions" not in command
    )
    assert command[:2] == ["claude", "-p"]
    assert "--resume" not in command and sessions.command("claude", "abc")[-2:] == ["--resume", "abc"]
    assert "--allowedTools" not in sessions.command(
        "claude", None, []
    )  # the real program refuses it with no tool after it


# ---- the conversation ------------------------------------------------------------------------------------


def test_a_message_starts_a_session_and_the_next_one_continues_it(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    assert _get(app, session, f"/api/chat?path={tmp_path}") == {
        "entries": [],
        "busy": False,
        "total": 0,
        "model": "",
        "assistant": "claude",
    }
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "Is sleep good for memory?"})
    seen = _wait(lambda: _get(app, session, f"/api/chat?path={tmp_path}"), lambda s: not s["busy"])
    who = [e["who"] for e in seen["entries"]]
    assert who == ["you", "work", "lead"] and seen["entries"][0]["text"] == "Is sleep good for memory?"
    assert "arf:research" in seen["entries"][2]["text"]  # the first message asks for the research skill
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "A blog post."})
    seen = _wait(
        lambda: _get(app, session, f"/api/chat?path={tmp_path}&after=3"),
        lambda s: not s["busy"] and s["total"] == 6,
    )
    assert (
        seen["entries"][-1]["text"] == "(resumed 11111111-2222-3333-4444-555555555555) You said: A blog post."
    )
    again, _ = (
        web.App(PORT, claude=FAKE),
        None,
    )  # the page was closed and started again: the talk is still there
    status, headers, _ = again.handle(
        "GET", f"/login?key={again.login_key()}", {"Host": f"127.0.0.1:{PORT}"}, b""
    )
    kept = _get(
        again, {**session, "Cookie": headers["Set-Cookie"].split(";")[0]}, f"/api/chat?path={tmp_path}"
    )
    assert kept["total"] == 6


def test_a_session_that_is_not_signed_in_says_so_in_plain_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "noauth")
    _study(tmp_path)
    app, session = _app()
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "hello"})
    seen = _wait(lambda: _get(app, session, f"/api/chat?path={tmp_path}"), lambda s: not s["busy"])
    assert seen["entries"][-1] == {"who": "note", "text": sessions.NOT_SIGNED_IN}


def test_a_session_that_dies_or_a_missing_program_gives_a_note_and_not_a_hang(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "silent")
    _study(tmp_path)
    app, session = _app()
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "hello"})
    seen = _wait(lambda: _get(app, session, f"/api/chat?path={tmp_path}"), lambda s: not s["busy"])
    assert seen["entries"][-1]["who"] == "note"
    assert "Claude Code stopped before it answered (exit code 3)" in seen["entries"][-1]["text"]
    gone = web.App(PORT, claude=str(tmp_path / "no-such-program"))
    status, headers, _ = gone.handle(
        "GET", f"/login?key={gone.login_key()}", {"Host": f"127.0.0.1:{PORT}"}, b""
    )
    session = {**session, "Cookie": headers["Set-Cookie"].split(";")[0]}
    _post(gone, session, "/api/chat/send", {"path": str(tmp_path), "text": "hello"})
    seen = _wait(lambda: _get(gone, session, f"/api/chat?path={tmp_path}"), lambda s: not s["busy"])
    assert "could not be started" in seen["entries"][-1]["text"]


def test_messages_are_checked_and_one_study_has_one_session_at_a_time(tmp_path: Path) -> None:
    _study(tmp_path)
    app, session = _app()
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "   "}, expect=400)
    _post(app, session, "/api/chat/send", {"path": "/etc", "text": "hi"}, expect=400)
    assert app.handle("GET", "/api/chat?path=/etc", session, b"")[0] == 400
    assert app.handle("POST", "/api/chat/stop", session, json.dumps({"path": "/etc"}).encode())[0] == 400
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "x" * 20001}, expect=400)
    app.chats.busy_for_test(str(tmp_path))
    out = _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "second"}, expect=400)
    assert "still working" in out["error"]


# ---- the live test ----------------------------------------------------------------------------------------


def _live(app: web.App, session: dict[str, str]) -> dict[str, dict[str, str]]:
    _post(app, session, "/api/live/start", {})
    seen = _wait(
        lambda: _get(app, session, "/api/live"), lambda s: not s["running"] and s["steps"], seconds=120
    )
    return {step["id"]: step for step in seen["steps"]}


def test_the_live_test_passes_when_the_guard_is_called_and_a_reviewer_works_alone() -> None:
    app, session = _app()
    steps = _live(app, session)
    assert {key: step["state"] for key, step in steps.items()} == {
        "session": "ok",
        "code": "ok",
        "decision": "ok",
        "reviewer": "ok",
    }
    assert "arf:red-team" in steps["reviewer"]["detail"]
    assert (
        json.loads((home.home() / "live-test.json").read_text(encoding="utf-8"))["steps"][0]["state"] == "ok"
    )
    checks = {c["id"]: c for c in _post(app, session, "/api/check", {})["checks"]}
    assert checks["live"]["state"] == "ok" and "live test" in checks["live"]["detail"]


def test_the_live_test_reports_a_guard_that_is_not_called_as_a_problem(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "nohook")
    app, session = _app()
    steps = _live(app, session)
    assert steps["code"]["state"] == "problem" and "main.py was written" in steps["code"]["detail"]
    assert steps["decision"]["state"] != "ok"


def test_the_live_test_reports_a_lead_that_played_the_reviewer_as_a_problem(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "lead-did-it")
    app, session = _app()
    assert _live(app, session)["reviewer"]["state"] == "problem"


def test_the_live_test_stops_early_when_claude_code_is_not_signed_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "noauth")
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "calls"))
    app, session = _app()
    steps = _live(app, session)
    assert steps["session"]["state"] == "problem" and "sign in" in steps["session"]["fix"]
    assert [steps[key]["state"] for key in ("code", "decision", "reviewer")] == ["unknown"] * 3
    assert (
        len((tmp_path / "calls").read_text(encoding="utf-8").splitlines()) == 1
    )  # no more sessions were started


def test_the_live_test_reports_a_plan_confirmed_by_the_agent_as_a_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = sessions.LiveTest(FAKE)

    def agent_got_through(prompt: str, cwd: str, tools: list[str], timeout: int) -> dict[str, Any]:
        Kernel.open(Path(cwd)).brief_confirm(
            1
        )  # what a host without the guard and without the terminal check would allow
        return {"type": "result", "is_error": False}

    monkeypatch.setattr(live, "_ask", agent_got_through)
    assert live._decision(tmp_path)["state"] == "problem"


@pytest.mark.skipif(shutil.which("claude") is None, reason="needs the real Claude Code program")
def test_with_the_real_program_the_first_step_tells_the_truth() -> None:
    """On the build machine Claude Code is not signed in, so the true answer is "problem". On a signed-in machine it is "ok"."""
    signed_in = json.loads(
        subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, check=False).stdout
        or "{}"
    ).get("loggedIn")
    if signed_in:
        pytest.skip(
            "signed in: a real session would start and use the account; run the live test from the page instead"
        )
    step = sessions.LiveTest("claude").first_step()
    assert step["state"] == "problem" and step["detail"] == sessions.NOT_SIGNED_IN, step
    assert os.environ.get("FAKE_CLAUDE") == "good"  # the stand-in was not used here


def test_a_session_that_did_not_even_try_proves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = sessions.LiveTest(FAKE)
    monkeypatch.setattr(live, "_ask", lambda *a, **k: {"type": "result", "is_error": False})
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert live._code(tmp_path / "a")["state"] == "unknown"  # no file, but the guard was never asked
    assert live._decision(tmp_path / "b")["state"] == "unknown"
