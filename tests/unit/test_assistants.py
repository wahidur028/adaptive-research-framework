"""Host selection, independent sessions and the Codex-to-ARF permission boundary."""

import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
from test_kernel import _through, _write
from test_web import HOST, _app, _get, _post, _study

from arf_kernel import assistants, codex_session, home, sessions
from arf_kernel.codex_tools import StudyTools
from arf_kernel.kernel import Kernel

FAKES = Path(__file__).resolve().parents[1] / "fakes"
LAUNCHER = FAKES.parents[1] / "plugin" / "bin" / "arf"


@pytest.fixture
def programs(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    return {"claude": str(FAKES / "claude"), "codex": str(FAKES / "codex")}


def _idle(chats: sessions.Chats, path: str) -> dict[str, Any]:
    end = time.monotonic() + 15
    while chats.read(path, 0)["busy"] and time.monotonic() < end:
        time.sleep(0.03)
    result = chats.read(path, 0)
    assert not result["busy"]
    return result


def test_models_come_from_each_cli_and_their_preferences_are_independent(programs: dict[str, str]) -> None:
    home.set_setting("model", "sonnet")
    app, headers = _app(**programs)
    assert _get(app, headers, "/api/overview")["assistant"] == "claude"
    assert app.handle("GET", "/api/models?assistant=codex", HOST, b"")[0] == 401
    old = _get(app, headers, "/api/models?assistant=claude")
    assert old["model"] == "sonnet" and old["live"]
    assert [item[0] for item in old["options"]] == ["", "opus", "sonnet", "haiku"]
    newer = _get(app, headers, "/api/models?assistant=codex")
    assert [item[0] for item in newer["options"]] == ["", "codex-test-one", "codex-test-two"]
    _post(app, headers, "/api/settings", {"assistant": "codex", "model": "sonnet"}, expect=400)
    _post(app, headers, "/api/settings", {"assistant": "another-program"}, expect=400)
    saved = _post(app, headers, "/api/settings", {"assistant": "codex", "model": "codex-test-two"})
    assert saved["assistant"] == "codex" and assistants.selected() == assistants.Choice(
        "codex", "codex-test-two"
    )
    assert home.setting("model") == "sonnet"
    restored = _post(app, headers, "/api/settings", {"assistant": "claude"})
    assert restored["model"] == "sonnet" and home.setting("codex_model") == "codex-test-two"


def test_switch_starts_the_selected_host_and_keeps_prior_messages_and_ledger(
    tmp_path: Path, programs: dict[str, str]
) -> None:
    kernel = _study(tmp_path)
    head = kernel.store.head().hash
    app, headers = _app(**programs)
    path = str(tmp_path)
    _post(app, headers, "/api/settings", {"assistant": "claude", "model": "sonnet"})
    _post(app, headers, "/api/chat/send", {"path": path, "text": "Prior Claude message."})
    first = _idle(app.chats, path)
    assert first["assistant"] == "claude" and first["model"] == "sonnet"
    _post(app, headers, "/api/settings", {"assistant": "codex", "model": "codex-test-two"})
    _post(app, headers, "/api/chat/send", {"path": path, "text": "New Codex message."})
    second = _idle(app.chats, path)
    assert second["assistant"] == "codex" and second["model"] == "codex-test-two"
    assert second["entries"][: len(first["entries"])] == first["entries"]
    assert "codex-test-two research-lead-thread started" in second["entries"][-1]["text"]
    assert app.chats._load(path)["session"] == "11111111-2222-3333-4444-555555555555"
    assert app.chats._load(path)["codex_session"] == "research-lead-thread"
    assert app.chats._load(path)["model"] == "sonnet"

    # A new app process finds the native Codex thread and the same local study.
    later, newer_headers = _app(**programs)
    _post(later, newer_headers, "/api/chat/send", {"path": path, "text": "Resume this study."})
    resumed = _idle(later.chats, path)
    assert "research-lead-thread resumed" in resumed["entries"][-1]["text"]
    _post(later, newer_headers, "/api/settings", {"assistant": "codex", "model": ""})
    _post(later, newer_headers, "/api/chat/send", {"path": path, "text": "Use the default."})
    default = _idle(later.chats, path)
    assert default["model"] == "codex-test-one" and "started" in default["entries"][-1]["text"]
    assert kernel.store.head().hash == head and kernel.store.verify().ok


def test_codex_broker_writes_docs_and_applies_design_and_researcher_gates(tmp_path: Path) -> None:
    kernel = Kernel.create(tmp_path, "New study")
    broker = StudyTools(tmp_path, "research-lead")
    assert not broker.call("arf_command", {"args": ["confirm"]})[0]
    assert not broker.call(
        "arf_command", {"args": ["--as", "design-reviewer", "review", "submit", "R1", "accept", "fake"]}
    )[0]
    assert not broker.call("arf_write_file", {"path": "main.py", "text": "print(42)\n"})[0]
    assert not broker.call("arf_write_file", {"path": ".arf/record.db", "text": "bad"})[0]
    assert not broker.call("arf_write_file", {"path": "../another-study.md", "text": "bad"})[0]
    assert not broker.call("arf_write_file", {"path": "researcher-files/upload.md", "text": "bad"})[0]
    assert broker.call("arf_write_file", {"path": "outputs/notes.md", "text": "Study notes.\n"})[0]
    assert "Study notes." in broker.call("arf_read_file", {"path": "outputs/notes.md"})[1]
    assert not (tmp_path / "main.py").exists()
    assert kernel.state().guard_denials == 2
    assert kernel.store.verify().ok


def test_codex_team_uses_its_own_role_and_records_a_real_review_ticket(
    tmp_path: Path, programs: dict[str, str]
) -> None:
    kernel = _through(tmp_path, 2)
    for kind in kernel.state().stages[3]["artifacts"]:
        kernel.artifact_register("architecture-team", kind, _write(tmp_path, f"{kind}.md"))
    ticket = kernel.review_request("research-lead", 3, "design-reviewer")
    events: list[dict[str, Any]] = []
    turn = codex_session.Turn(
        programs["codex"], tmp_path, "codex-test-two", codex_session.Stop(), events.append
    )
    assert turn.run(f"fixture-review-ticket: {ticket}", None) == (True, False, False)
    assert kernel.state().tickets[ticket]["verdict"] == "accept"
    teams: dict[str, str] = {}
    stream = [row for event in events for row in sessions.entries(event, teams)]
    assert any(row.get("team_name") == "Design reviewer" and row["who"] == "team" for row in stream)
    assert kernel.store.verify().ok and 3 not in kernel.state().gates


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("signed-out", "codex login"),
        ("wide", "expected permissions"),
        ("external", "external tools"),
    ],
)
def test_unready_codex_never_falls_back_or_starts_a_model_turn(
    mode: str,
    expected: str,
    programs: dict[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_CODEX", mode)
    kernel = _study(tmp_path)
    before = kernel.store.head().hash
    app, headers = _app(**programs)
    _post(app, headers, "/api/settings", {"assistant": "codex", "model": ""})
    _post(app, headers, "/api/chat/send", {"path": str(tmp_path), "text": "Start the study."})
    read = _idle(app.chats, str(tmp_path))
    assert expected in read["entries"][-1]["text"]
    assert all(row["who"] != "lead" for row in read["entries"])
    saved = _get(app, headers, "/api/chat?" + urlencode({"path": str(tmp_path)}))
    assert json.dumps(saved) == json.dumps(read)
    assert kernel.store.head().hash == before
