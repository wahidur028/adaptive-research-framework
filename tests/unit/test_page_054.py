"""The page after the first full real interview (owner, 1 Dec 2026, 19:52, version 0.5.3).

"the next button to go for the next task is not there. and in the setting there is no option to change to
model. so i do not know which model is working for that." Also from the builder's list: a conversation from
before an update still carries the old skill text.

Written before the code. `test_browser.py` checks the layout and the next-step button in a real browser.
The sessions here are the stand-in program `tests/fakes/claude`.
"""

import json
import sys
from pathlib import Path

import pytest
from test_everything_on_the_page import _app, _chat, _wait
from test_web import _get, _post

from arf_kernel import __version__, home, sessions
from arf_kernel.kernel import Kernel

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _places(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    monkeypatch.setenv("FAKE_ARF", str(ROOT / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")


def _study(tmp_path: Path) -> str:
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    return str(tmp_path)


# ---- the model ------------------------------------------------------------------------------------------


def test_without_a_choice_claude_code_uses_its_own_model_and_a_choice_goes_on_the_command_line() -> None:
    assert "--model" not in sessions.command("claude", None)
    line = sessions.command("claude", "abc", model="opus")
    assert line[line.index("--model") + 1] == "opus" and line[-2:] == ["--resume", "abc"]
    assert line[line.index("-p") + 1].startswith("--")


def test_the_settings_keep_the_model_and_refuse_what_is_not_a_model_name() -> None:
    app, session = _app()
    seen = _get(app, session, "/api/overview")
    assert seen["model"] == "" and [m[0] for m in seen["model_options"]][:1] == [""]
    assert {"opus", "sonnet", "haiku"} <= {m[0] for m in seen["model_options"]}
    assert _post(app, session, "/api/settings", {"model": "opus"})["model"] == "opus"
    assert _get(app, session, "/api/overview")["model"] == "opus" and home.setting("model") == "opus"
    assert (
        _post(app, session, "/api/settings", {"model": "claude-sonnet-5-5"})["model"] == "claude-sonnet-5-5"
    )
    for bad in ("--dangerously-skip-permissions", "opus --resume x", "a" * 81, 5, "-m", "opus;ls"):
        _post(app, session, "/api/settings", {"model": bad}, expect=400)
    assert home.setting("model") == "claude-sonnet-5-5"
    assert (
        _post(app, session, "/api/settings", {"model": ""})["model"] == ""
    )  # back to Claude Code's own choice


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_session_uses_the_chosen_model_and_the_page_shows_the_model_that_worked(tmp_path: Path) -> None:
    app, session = _app()
    path = _study(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    assert chat["model"] == "claude-opus-5-5"  # what Claude Code said it used, with no choice made
    _post(app, session, "/api/settings", {"model": "sonnet"})
    _post(app, session, "/api/chat/send", {"path": path, "text": "again"})
    chat = _wait(
        lambda: _chat(app, session, path), lambda c: not c["busy"] and c["model"] != "claude-opus-5-5"
    )
    assert chat["model"] == "sonnet"  # the stand-in reports the name it was given
    assert not any(e["who"] in ("model", "session") for e in chat["entries"])


# ---- a conversation from before an update ------------------------------------------------------------------


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_after_an_update_the_conversation_starts_fresh_from_the_record(tmp_path: Path) -> None:
    """A continued session still holds the old text of the skill. So the lead would work by the old rules."""
    app, session = _app()
    path = _study(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    file = app.chats._file(path)
    stored = json.loads(file.read_text(encoding="utf-8"))
    assert stored["version"] == __version__
    stored["version"] = "0.5.2"  # this conversation was held with an older version
    file.write_text(json.dumps(stored), encoding="utf-8")
    _post(app, session, "/api/chat/send", {"path": path, "text": "go on please"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    notes = [e["text"] for e in chat["entries"] if e["who"] == "note"]
    assert sum("was updated" in n and "new conversation" in n for n in notes) == 1
    last = chat["entries"][-1]["text"]
    assert "go on please" in last and "(resumed" not in last and "arf status" in last
    _post(app, session, "/api/chat/send", {"path": path, "text": "and once more"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    assert "(resumed" in chat["entries"][-1]["text"]  # the same version: the conversation goes on
    assert sum("was updated" in e["text"] for e in chat["entries"] if e["who"] == "note") == 1


# ---- the words on the page ---------------------------------------------------------------------------------


def test_the_page_script_keeps_its_rules() -> None:
    script = (ROOT / "src" / "arf_kernel" / "static" / "app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in script and "insertAdjacentHTML" not in script and "document.write" not in script
    assert "Your next step" in script and "Go on with the next step" in script
    assert 'startsWith("https://")' in script  # a link in the lead's text opens only a web address
