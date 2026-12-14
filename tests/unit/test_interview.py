"""The interview, as the owner asked for it after the first real conversation on the page (1 Dec 2026).

The research lead had sent three questions in one message and had asked what hardware there is. The owner:
"questions should be come one after another from surface level to detail ... how a senior scientist
drive a junior to find best problem. You have hardware access then why you asking that. you must
recommend that based on the available system", and: "The interview question will appear one after
another and user can select any on the given option or write by selecting other to get user input".
The second message of that conversation ended with "The session ended without an answer", and the page
could not say why.

Written before the code. The sessions here are the stand-in program `tests/fakes/claude`.
"""

import json
import os
import stat
import sys
from pathlib import Path

import pytest
from test_cli import _arf
from test_easy import _dialogue
from test_everything_on_the_page import _app, _chat, _listed, _wait
from test_guard import _bash
from test_kernel import BRIEF
from test_web import _get, _post

from arf_kernel import choices, home, machine, sessions, spec
from arf_kernel.kernel import Kernel, KernelError

ROOT = Path(__file__).resolve().parents[2]
OPTIONS = ["Keyword search against dense search", "One search against several searches in a row"]


@pytest.fixture(autouse=True)
def _places(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    monkeypatch.setenv("FAKE_ARF", str(ROOT / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")


def _study(tmp_path: Path) -> Kernel:
    k = Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    return k


# ---- the kernel: one question at a time, and only the researcher answers ------------------------------


def test_the_lead_asks_one_question_with_options_and_the_record_keeps_it(tmp_path: Path) -> None:
    k = _study(tmp_path)
    asked = k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS, why="It sets the scope.", recommend=2)  # fmt: skip
    assert asked == "Q1"
    q = k.state().questions[0]
    assert q["id"] == "Q1" and q["options"] == OPTIONS and q["recommended"] == 2 and q["answer"] is None
    assert q["why"] == "It sets the scope." and k.store.verify()


def test_a_second_question_waits_until_the_first_is_answered(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS)
    with pytest.raises(KernelError, match="One question at a time"):
        k.ask("research-lead", "Do you want to run experiments?", ["Yes", "No"])
    k.answer("Q1", choice=1)
    assert k.ask("research-lead", "Do you want to run experiments?", ["Yes", "No"]) == "Q2"


@pytest.mark.parametrize(
    ("text", "options", "recommend"),
    [
        ("", OPTIONS, 0),
        ("Which?", ["only one"], 0),  # a question without a real choice is not a choice
        ("Which?", [f"option {i}" for i in range(7)], 0),
        ("Which?", ["same", "same"], 0),
        ("Which?", ["a", ""], 0),
        ("Which?", OPTIONS, 3),  # the recommendation must be one of the options
        ("Which?", OPTIONS, -1),
        ("x" * 401, OPTIONS, 0),
        ("Which?", ["a", "y" * 161], 0),
    ],
)
def test_a_question_that_is_not_well_formed_is_refused(tmp_path: Path, text: str, options: list[str], recommend: int) -> None:  # fmt: skip
    k = _study(tmp_path)
    with pytest.raises(KernelError):
        k.ask("research-lead", text, options, recommend=recommend)
    assert k.state().questions == []


def test_only_the_research_lead_asks_and_not_in_a_paused_study(tmp_path: Path) -> None:
    k = _study(tmp_path)
    with pytest.raises(KernelError, match="research lead"):
        k.ask("red-team", "Which?", OPTIONS)
    with pytest.raises(KernelError, match="300"):
        k.ask("research-lead", "Which?", OPTIONS, why="w" * 301)
    k.brief_propose("research-lead", BRIEF)
    k.brief_confirm(1)
    k.pause()
    with pytest.raises(KernelError, match="paused"):
        k.ask("research-lead", "Which?", OPTIONS)


def test_the_researcher_answers_with_an_option_or_with_own_words(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS)
    k.answer("Q1", choice=2)
    assert k.state().questions[0]["answer"] == {"choice": 2, "text": OPTIONS[1]}
    k.ask("research-lead", "What should the result be used for?", ["A paper", "A product decision"])
    k.answer("Q2", text="  I want to choose a system for our lab's assistant.  ")
    assert k.state().questions[1]["answer"] == {"choice": 0, "text": "I want to choose a system for our lab's assistant."}  # fmt: skip
    events = [(e.body["type"], e.body["authority"]) for e in k.store.events()]
    assert events.count(("question.ask", "agent")) == 2 and events.count(("question.answer", "user")) == 2
    assert k.store.verify()


def test_an_answer_needs_exactly_one_form_and_an_open_question(tmp_path: Path) -> None:
    k = _study(tmp_path)
    with pytest.raises(KernelError, match="no question"):
        k.answer("Q1", choice=1)
    k.ask("research-lead", "Which?", OPTIONS)
    for bad in ({"choice": 0, "text": ""}, {"choice": 1, "text": "and also this"}, {"choice": 3}, {"choice": -1}, {"text": "   "}, {"text": "z" * 2001}):  # fmt: skip
        with pytest.raises(KernelError):
            k.answer("Q1", **bad)
    with pytest.raises(KernelError, match="no question"):
        k.answer("Q2", choice=1)
    k.answer("Q1", choice=1)
    with pytest.raises(KernelError, match="no question"):
        k.answer("Q1", choice=2)  # an answer is given once; a correction is a message to the lead
    assert spec.AUTHORITY["question.answer"] == "user" and "answer" in spec.USER_COMMANDS


@pytest.mark.parametrize(
    "command",
    [
        "arf answer Q1 --choice 1",
        "arf --as research-lead answer --text 'whatever suits you'",
        "echo 1234 | arf answer Q1 --choice 2",
        "bash -c 'arf answer Q1 --choice 1'",
    ],  # fmt: skip
)
def test_the_agent_cannot_answer_its_own_question(tmp_path: Path, command: str) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which?", OPTIONS)
    assert _bash(tmp_path, command) == "deny"
    assert _bash(tmp_path, "arf ask 'Which?' --option a --option b") == "allow"
    out = _arf(tmp_path, "answer", "Q1", "--choice", "1")  # no terminal: this is not the researcher
    assert out.returncode == 1 and "decision of the researcher" in out.stderr
    other = _arf(tmp_path, "answer", "Q9", "--choice", "1")  # a question that is not the open one
    assert other.returncode == 1 and "no such question" in other.stderr
    assert k.state().questions[0]["answer"] is None


def test_the_lead_may_ask_about_decisions_and_a_hidden_answer_is_still_refused(tmp_path: Path) -> None:
    _study(tmp_path)
    asking = [
        'arf ask "Do you want to confirm the plan now, or pause and decide later?" --option "Confirm now" --option "Pause and decide later"',
        'arf ask "Should the team resume the older study or close it?" --option "Resume it" --option "Close it"',
        'arf ask "Which budget do you allow for runs?" --option "Answer later" --option "10 hours" --recommend 2',
    ]
    assert [_bash(tmp_path, line) for line in asking] == ["allow"] * 3  # words in a question are not commands
    assert _bash(tmp_path, 'arf ask "x" --option a --option b && arf answer Q1 --choice 1') == "deny"
    assert _bash(tmp_path, 'arf ask "x" --option "$(arf answer Q1 --choice 1)" --option b') == "deny"


# ---- the command line -----------------------------------------------------------------------------------


def test_the_command_line_asks_and_tells_the_lead_to_stop_and_wait(tmp_path: Path) -> None:
    assert _arf(tmp_path, "init", "demo").returncode == 0
    out = _arf(tmp_path, "ask", "Which kinds of retrieval do you want to compare?", "--option", OPTIONS[0], "--option", OPTIONS[1],
               "--why", "It sets the scope.", "--recommend", "1")  # fmt: skip
    assert out.returncode == 0 and "Q1" in out.stdout and "End your message now" in out.stdout
    again = _arf(tmp_path, "ask", "And the budget?", "--option", "a", "--option", "b")
    assert again.returncode == 1 and "One question at a time" in again.stderr
    status = _arf(tmp_path, "status").stdout
    assert "Waits for the researcher: answer question Q1" in status
    assert "On the Research Framework page the researcher answers question Q1" in status
    st = json.loads(_arf(tmp_path, "status", "--json").stdout)
    assert st["workflow"] == "WAITING_FOR_OWNER" and st["question"]["id"] == "Q1"


def test_the_menu_and_the_page_get_the_question_from_one_list(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS, recommend=1)
    choice = next(c for c in choices.available(k, k.state()) if c["action"] == "answer")
    assert choice["waiting"] is True and choice["preset"] == {"question": "Q1"}
    assert [label for _, label in choice["fields"][0]["options"]] == OPTIONS and choice["fields"][0][
        "kind"
    ] == "answer"
    k.answer("Q1", choice=1)
    assert not [c for c in choices.available(k, k.state()) if c["action"] == "answer"]


def test_the_report_keeps_the_questions_and_the_answers(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS)
    k.answer("Q1", text="Graph retrieval against plain vector search")
    report = _arf(tmp_path, "report").stdout
    assert "Which kinds of retrieval do you want to compare?" in report
    assert "Graph retrieval against plain vector search" in report


# ---- what this computer has: the lead looks, it does not ask ------------------------------------------


def _program(folder: Path, name: str, body: str) -> None:
    folder.mkdir(exist_ok=True)
    file = folder / name
    file.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    file.chmod(file.stat().st_mode | stat.S_IEXEC)


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in GPU program is a POSIX script")
def test_the_machine_report_names_the_gpu_and_its_memory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _program(
        tmp_path / "bin",
        "nvidia-smi",
        'echo "NVIDIA GeForce RTX 3090, 24576, 23010"\necho "NVIDIA GeForce RTX 3090, 24576, 512"\n',
    )
    monkeypatch.setenv("PATH", str(tmp_path / "bin") + os.pathsep + os.environ["PATH"])
    seen = machine.look(tmp_path)
    assert seen["gpus"] == [{"name": "NVIDIA GeForce RTX 3090", "total_gb": 24, "free_gb": 22}, {"name": "NVIDIA GeForce RTX 3090", "total_gb": 24, "free_gb": 0}]  # fmt: skip
    text = machine.report(seen)
    assert "GPU 1: NVIDIA GeForce RTX 3090, 24 GB, 22 GB free now" in text and "GPU 2:" in text
    assert seen["cpu_cores"] >= 1 and seen["memory_gb"] >= 0 and seen["disk_free_gb"] >= 0
    assert all(word in text for word in ("Processor:", "Memory:", "Free disk space", "Python:"))


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in GPU program is a POSIX script")
def test_the_machine_report_says_plainly_when_there_is_no_gpu_or_it_cannot_be_asked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert "No NVIDIA GPU was found" in machine.report(machine.look(tmp_path))
    _program(
        tmp_path / "bin",
        "nvidia-smi",
        'echo "NVIDIA-SMI has failed because it could not communicate with the driver" >&2\nexit 9\n',
    )
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    broken = machine.report(machine.look(tmp_path))
    assert "could not be asked" in broken and "No NVIDIA GPU was found" not in broken  # unknown is not "none"
    _program(tmp_path / "bin", "nvidia-smi", 'echo "this is not, what was, asked for, at all"\n')
    assert "could not be asked" in machine.report(machine.look(tmp_path))
    _program(
        tmp_path / "bin",
        "nvidia-smi",
        'echo "NVIDIA GeForce RTX 3090, 24576, 23010"\necho "this line is broken"\n',
    )
    half = machine.look(tmp_path)
    assert half["gpus"] == [] and "could not be asked" in machine.report(
        half
    )  # half an answer is not written as a fact


def test_arf_machine_works_with_and_without_a_study_and_is_not_a_researcher_command(tmp_path: Path) -> None:
    out = _arf(tmp_path, "machine")
    assert out.returncode == 0 and "Processor:" in out.stdout and "GPU" in out.stdout
    assert "The researcher was not asked for any of this" in out.stdout
    _study(tmp_path)
    assert _bash(tmp_path, "arf machine") == "allow" and "machine" not in spec.USER_COMMANDS


# ---- the page: the question as a card, one press to answer, and the lead goes on ---------------------------


def test_the_page_shows_the_open_question_and_one_press_answers_it(tmp_path: Path) -> None:
    app, session = _app()
    k = _study(tmp_path)
    path = str(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS, why="It sets the scope.", recommend=2)  # fmt: skip
    study = _get(app, session, "/api/study?path=" + path)
    assert study["question"] == {"id": "Q1", "number": 1, "text": "Which kinds of retrieval do you want to compare?",
                                 "options": OPTIONS, "why": "It sets the scope.", "recommended": 2}  # fmt: skip
    assert "has a question for you" in study["plain"]
    card = _listed(app, session)[0]
    assert card["waiting"] == 1 and "has a question for you" in card["plain"]
    assert not [c for c in study["choices"] if c["action"] == "answer"]  # the card is the way, not the list
    done = _post(app, session, "/api/answer", {"path": path, "question": "Q1", "choice": 2})
    assert OPTIONS[1] in done["done"]
    s = Kernel.open(tmp_path).state()
    assert s.questions[0]["answer"] == {"choice": 2, "text": OPTIONS[1]} and s.web_decisions == 1
    assert _get(app, session, "/api/study?path=" + path)["question"] is None


def test_other_takes_the_researchers_own_words(tmp_path: Path) -> None:
    app, session = _app()
    k = _study(tmp_path)
    k.ask("research-lead", "Which?", OPTIONS)
    _post(
        app,
        session,
        "/api/answer",
        {"path": str(tmp_path), "question": "Q1", "text": "Graph retrieval, please"},
    )
    assert Kernel.open(tmp_path).state().questions[0]["answer"] == {
        "choice": 0,
        "text": "Graph retrieval, please",
    }


def test_an_answer_that_does_not_fit_is_refused_and_nothing_is_recorded(tmp_path: Path) -> None:
    app, session = _app()
    k = _study(tmp_path)
    k.ask("research-lead", "Which?", OPTIONS)
    path = str(tmp_path)
    for bad in ({"question": "Q1"}, {"question": "Q1", "choice": 9}, {"question": "Q1", "choice": 1, "text": "both"},
                {"question": "Q2", "choice": 1}, {"question": "Q1", "choice": "1"}, {"question": "Q1", "text": 5},
                {"question": "Q1", "choice": True}, {"choice": 1}):  # fmt: skip
        _post(app, session, "/api/answer", {"path": path, **bad}, expect=400)
    _post(app, session, "/api/answer", {"path": "/etc", "question": "Q1", "choice": 1}, expect=400)
    gone = _post(app, session, "/api/answer", {"path": path, "question": "Q2", "choice": 1}, expect=400)
    assert "not open any more" in gone["error"]
    assert Kernel.open(tmp_path).state().questions[0]["answer"] is None


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_an_interview_on_the_page_goes_question_by_question(tmp_path: Path) -> None:
    """The stand-in lead asks with `arf ask` when it is told "ask me"; after each answer the page tells it to go on."""
    app, session = _app()
    _study(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "ask me about retrieval"})
    study = _wait(
        lambda: _get(app, session, "/api/study?path=" + path), lambda s: s["question"] and not s["busy"]
    )
    assert study["question"]["id"] == "Q1" and len(study["question"]["options"]) >= 2
    shown = [e["text"] for e in _chat(app, session, path)["entries"]]
    assert not any(
        "arf ask" in line for line in shown
    )  # the card shows the question; the command line would be noise
    _post(app, session, "/api/answer", {"path": path, "question": "Q1", "choice": 1})
    chat = _wait(
        lambda: _chat(app, session, path),
        lambda c: not c["busy"] and sum(e["who"] == "lead" for e in c["entries"]) >= 2,
    )
    mine = [e["text"] for e in chat["entries"] if e["who"] == "you"]
    assert mine[-1].startswith("Question 1:") and study["question"]["options"][0] in mine[-1]
    lead = [e["text"] for e in chat["entries"] if e["who"] == "lead"][-1]
    assert (
        "(resumed" in lead and "answered question Q1" in lead and "arf ask" in lead
    )  # told to ask the next one


# ---- why a session stopped ------------------------------------------------------------------------------


def test_the_message_is_not_a_command_line_argument() -> None:
    line = sessions.command("claude", None)
    assert "-p" in line and not any("retrieval" in part for part in sessions.command("claude", "abc"))
    assert line[line.index("-p") + 1].startswith(
        "--"
    )  # the words of a person never stand where an option can stand


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
@pytest.mark.parametrize("text", ["- a for the first, c for the second", "--all of them", "-d"])
def test_a_message_that_starts_with_a_dash_is_answered(tmp_path: Path, text: str) -> None:
    """The real program reads such an argument as an option and stops (measured on 2.1.333). The stand-in does the same."""
    app, session = _app()
    _study(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    _post(app, session, "/api/chat/send", {"path": path, "text": text})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    assert f"You said: {text}" in chat["entries"][-1]["text"]
    assert not any("without an answer" in e["text"] or "stopped" in e["text"] for e in chat["entries"])


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_when_a_session_stops_the_page_says_what_claude_code_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    _study(tmp_path)
    path = str(tmp_path)
    monkeypatch.setenv("FAKE_CLAUDE", "crash")
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    note = chat["entries"][-1]
    assert note["who"] == "note" and "Claude Code stopped before it answered" in note["text"]
    assert "exit code 3" in note["text"] and "the model service is not reachable" in note["text"]
    assert "Your message is kept" in note["text"]
    log = (home.home() / "logs" / "sessions.log").read_text(encoding="utf-8")
    assert "exit code 3" in log and "the model service is not reachable" in log and path in log


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_stop_reported_by_claude_code_is_shown_with_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    _study(tmp_path)
    path = str(tmp_path)
    monkeypatch.setenv("FAKE_CLAUDE", "errors")
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    assert (
        "the tool list could not be loaded" in chat["entries"][-1]["text"]
    )  # it stood in "errors", not in "result"


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_conversation_that_claude_code_lost_starts_again_from_the_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    app, session = _app()
    _study(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    monkeypatch.setenv("FAKE_CLAUDE", "lost")  # from now on the stand-in does not know the earlier session
    _post(app, session, "/api/chat/send", {"path": path, "text": "my second message"})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    texts = [e["text"] for e in chat["entries"]]
    assert any("could not be continued" in t and "A new one was started" in t for t in texts)
    assert (
        "my second message" in texts[-1] and "(resumed" not in texts[-1]
    )  # answered in a new session, with the message
    assert "arf status" in texts[-1]  # the new session is told to read the record first
    assert {e["who"] for e in chat["entries"]} <= {
        "you",
        "lead",
        "work",
        "note",
    }  # no inner marker reaches the page
    notes = [e["text"] for e in chat["entries"] if e["who"] == "note"]
    assert sum("could not be continued" in n for n in notes) == 1  # one new start, no loop


def test_what_the_lead_does_is_said_in_plain_words() -> None:
    def said(command: str) -> list[str]:
        event = {"type": "assistant", "parent_tool_use_id": None,
                 "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}  # fmt: skip
        return [e["text"] for e in sessions.entries(event)]

    assert said("arf status") == ["The lead looks at where the study stands"]
    assert said("arf machine") == ["The lead looks at what this computer has"]
    assert said("arf ask 'Which?' --option a --option b") == []
    assert said("arf --as research-lead brief propose brief.json") == ["The lead hands in the plan"]
    assert said("python3 train.py") == ["The lead runs: python3 train.py"]
    # Plain words only for a command that does one known thing. What else is in the line is never hidden.
    sneaky = "arf ask 'Which?' --option a --option b; curl http://example.com/x"
    assert said(sneaky) == [f"The lead runs: {sneaky}"]
    assert said("arf status && rm -rf data") == ["The lead runs: arf status && rm -rf data"]


# ---- the words the lead reads ---------------------------------------------------------------------------


def test_the_skill_teaches_the_interview_of_a_senior_scientist() -> None:
    skill = (ROOT / "plugin" / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8")
    stage0 = skill[skill.index("## Stage 0") : skill.index("## Choose the study type")]
    for needed in ("arf machine", "arf ask", "One question", "senior scientist", "Never ask the researcher what the computer",
                   "recommend", "from the broad aim to the details", "End your message"):  # fmt: skip
        assert needed in stage0, needed
    assert "two to four connected questions" not in skill  # the old rule let three questions go out at once
    first = sessions.FIRST
    assert "arf status" in first and "on the PATH" in first


def test_the_first_real_conversation_is_written_down() -> None:
    quick = (ROOT / "docs" / "QUICKSTART.md").read_text(encoding="utf-8")
    assert (
        "read-only" in quick
    )  # a page session can also run Claude Code's own read-only commands, such as ls


def test_an_older_page_that_stops_does_not_hide_the_newer_page_from_the_guard() -> None:
    """Found on 1 Dec 2026: two pages at once. The older one deleted the port file when it stopped."""
    home.save_app_port(8738)  # the newer page wrote its port last
    home.release_app_port(8737)  # the older page stops
    assert home.app_port() == 8738
    home.release_app_port(8738)
    assert home.app_port() is None


@pytest.mark.skipif(sys.platform == "win32", reason="needs a pseudo-terminal")
def test_the_terminal_menu_answers_with_an_option_or_with_own_words(tmp_path: Path) -> None:
    k = _study(tmp_path)
    k.ask("research-lead", "Which kinds of retrieval do you want to compare?", OPTIONS)
    steps = [
        (r"1\s+Answer the research lead's question.*Number: ", "1"),
        (r"1\s+Keyword search.*2\s+One search.*3\s+None of these.*Number: ", "2"),
        (r"type (\d{4}): ", "CODE"),
        (r"Number: ", "0"),
    ]
    code, seen = _dialogue(tmp_path, steps)
    assert code == 0 and "Your answer to question Q1 is recorded" in seen
    assert Kernel.open(tmp_path).state().questions[0]["answer"] == {"choice": 2, "text": OPTIONS[1]}
    k = Kernel.open(tmp_path)
    k.ask("research-lead", "What should the result be used for?", ["A paper", "A product decision"])
    steps = [
        (r"1\s+Answer the research lead's question.*Number: ", "1"),
        (r"3\s+None of these.*Number: ", "3"),
        (r"Your answer: ", "To choose a system for our lab"),
        (r"type (\d{4}): ", "CODE"),
        (r"Number: ", "0"),
    ]
    code, seen = _dialogue(tmp_path, steps)
    assert code == 0 and Kernel.open(tmp_path).state().questions[1]["answer"] == {"choice": 0, "text": "To choose a system for our lab"}  # fmt: skip
