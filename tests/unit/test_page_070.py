"""The page in 0.7.0, after the owner's use of a real study with runs (2 Dec 2026).

1. While a run is in progress the page says that the team works, and it does not ask to go on.
2. When the run ends, the page tells the lead by itself.
3. Each decision is one block with its reason, and the confirm step says what happens.
4. Files for the team can be added in the chat box: many, and large.
"""

import io
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest
from test_everything_on_the_page import _chat, _wait
from test_kernel import BRIEF, _through
from test_web import HOST, _app, _get, _post

from arf_kernel import choices, home, web
from arf_kernel.cli import run_folder
from arf_kernel.kernel import Kernel

posix = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")


def _running(k: Kernel, command: str = "python train.py") -> str:
    """A run that the record holds as started, with a live process behind it (this test itself)."""
    job = k.job_reserve("experiment-team", 4, command, expect="loss below 1.92", experiment="E01")
    k.job_dispatch("experiment-team", job)
    run_folder(k, job).mkdir(parents=True, exist_ok=True)
    (run_folder(k, job) / "pid").write_text(str(os.getpid()), encoding="utf-8")
    return job


# ---- a run in progress ------------------------------------------------------------------------------------------


def test_while_a_run_is_in_progress_the_page_says_that_the_team_works(tmp_path: Path) -> None:
    app, session = _app()
    k = _through(tmp_path, 3)
    home.remember(tmp_path)
    path = str(tmp_path)
    before = _get(app, session, "/api/study?path=" + path)
    assert before["running"] == [] and before["plain"] == "The team stopped. It waits for you to continue."
    job = _running(k)
    during = _get(app, session, "/api/study?path=" + path)
    assert during["running"] == [job] and during["busy"] is False
    assert (
        during["plain"] == f"Run {job} is in progress on this computer. You do not have to do anything now."
    )
    assert during["words"]["working"] == (
        "You do not have to do anything now. The next step appears here when the team needs you."
    ), "the owner's own words for this state"
    assert _get(app, session, "/api/overview")["studies"][0]["plain"] == during["plain"]
    k.job_settle("experiment-team", job, 4, 0)
    after = _get(app, session, "/api/study?path=" + path)
    assert after["running"] == [] and "stopped" in after["plain"]


def test_a_decision_that_waits_is_named_also_while_a_run_is_in_progress(tmp_path: Path) -> None:
    app, session = _app()
    k = _through(tmp_path, 3)
    k.runs_set("ask")
    home.remember(tmp_path)
    _running_job = k.job_reserve("experiment-team", 1, "python a.py", expect="x")
    k.job_allow(_running_job)
    k.job_dispatch("experiment-team", _running_job)
    run_folder(k, _running_job).mkdir(parents=True, exist_ok=True)
    (run_folder(k, _running_job) / "pid").write_text(str(os.getpid()), encoding="utf-8")
    k.job_reserve("experiment-team", 1, "python b.py", expect="y")
    seen = _get(app, session, "/api/study?path=" + str(tmp_path))
    assert seen["running"] == [_running_job] and seen["plain"] == "The team needs your decision."


@posix
def test_when_a_run_ends_the_page_tells_the_lead_by_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = Path(__file__).resolve().parents[1] / "fakes" / "claude"
    monkeypatch.setenv("FAKE_ARF", str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    app, session = _app(claude=str(fake))
    k = _through(tmp_path, 3)
    home.remember(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "Start the first run."})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    assert app.watch_runs() == [], "the first look only notes what is there"
    job = _running(k)
    assert app.watch_runs() == [] and app.watch_runs() == [], "a run in progress tells nobody anything"
    said_before = len(_chat(app, session, path)["entries"])
    k.job_settle("experiment-team", job, 4, 0)
    assert app.watch_runs() == [path]
    chat = _wait(
        lambda: _chat(app, session, path),
        lambda c: not c["busy"] and len(c["entries"]) > said_before + 1,
    )
    notes = [e["text"] for e in chat["entries"] if e["who"] == "note"]
    assert f"Run {job} has ended. The research lead continues the work now." in notes
    lead = [e["text"] for e in chat["entries"] if e["who"] == "lead"][-1]
    assert f"run {job} has ended: finished" in lead and "(resumed" in lead, (
        "the lead got the news in the same session"
    )
    assert sum(e["who"] == "you" for e in chat["entries"]) == 1, (
        "the page put no words into the person's mouth"
    )
    assert app.watch_runs() == [], "the same end is told once"


def test_a_run_that_had_ended_before_the_page_looked_first_tells_nobody(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page starts hours after a run ended: the lead is not woken for old news."""
    app, _ = _app()
    k = _through(tmp_path, 3)
    home.remember(tmp_path)
    old = _running(k)
    k.job_settle("experiment-team", old, 4, 0)
    told: list[str] = []

    def tell(path: str, shown: str, prompt: str, who: str = "note", *, queue_if_busy: bool = True) -> bool:
        told.append(shown)
        return True

    monkeypatch.setattr(app.chats, "tell", tell)
    assert app.watch_runs() == [] and app.watch_runs() == [] and told == []


def test_a_run_that_ended_between_two_looks_is_told_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _ = _app()
    k = _through(tmp_path, 3)
    home.remember(tmp_path)
    told: list[tuple[str, str]] = []

    def tell(path: str, shown: str, prompt: str, who: str = "note", *, queue_if_busy: bool = True) -> bool:
        told.append((shown, prompt))
        return True

    monkeypatch.setattr(app.chats, "tell", tell)
    app.watch_runs()
    first = _running(k, "pip install x")
    k.job_settle("experiment-team", first, 0, 0)  # reserved, started and ended before the next look
    second = _running(k, "python fail.py")
    k.job_settle("experiment-team", second, 4, 3)
    assert app.watch_runs() == [str(tmp_path)]
    assert len(told) == 1, "one message for both"
    assert told[0][0] == f"Runs {first}, {second} have ended. The research lead continues the work now."
    assert (
        f"run {first} has ended: finished" in told[0][1]
        and f"run {second} has ended: failed (exit code 3)" in told[0][1]
    )
    assert "arf job output" in told[0][1] and "arf job result" in told[0][1]


def test_the_lead_is_not_told_when_the_researcher_stopped_the_team_or_paused_the_study(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    k = _through(tmp_path, 3)
    home.remember(tmp_path)
    path = str(tmp_path)
    told: list[str] = []

    def tell(path: str, shown: str, prompt: str, who: str = "note", *, queue_if_busy: bool = True) -> bool:
        told.append(shown)
        return True

    monkeypatch.setattr(app.chats, "tell", tell)
    app.watch_runs()
    # 1. the researcher pressed "Stop the team": nothing starts by itself after that
    _post(app, session, "/api/chat/stop", {"path": path})
    job = _running(k)
    app.watch_runs()
    k.job_settle("experiment-team", job, 4, 0)
    assert app.watch_runs() == [] and told == []
    # 2. a message from the researcher lifts the stop
    monkeypatch.setattr(app.chats, "send", lambda path, text, prompt=None: None)
    _post(app, session, "/api/chat/send", {"path": path, "text": "go on"})
    job = _running(k)
    app.watch_runs()
    k.job_settle("experiment-team", job, 4, 0)
    assert app.watch_runs() == [path] and len(told) == 1
    # 3. a paused study: a run that ends while the researcher holds the work tells nobody
    job = _running(k)
    app.watch_runs()
    k.pause()
    Kernel.open(tmp_path).job_settle("experiment-team", job, 4, 0)
    assert app.watch_runs() == [] and len(told) == 1
    # 4. the lead is at work: it can see the run itself
    k.resume()
    job = _running(k)
    app.watch_runs()
    app.chats.busy_for_test(path)
    k.job_settle("experiment-team", job, 4, 0)
    assert app.watch_runs() == [] and len(told) == 1


def test_a_study_whose_record_cannot_be_read_does_not_stop_the_watching(tmp_path: Path) -> None:
    app, _ = _app()
    (tmp_path / "broken").mkdir()
    Kernel.create(tmp_path / "broken", "broken")
    home.remember(tmp_path / "broken")
    (tmp_path / "broken" / ".arf" / "record.db").write_bytes(b"not a record")
    assert app.watch_runs() == []


def test_the_script_shows_working_and_no_go_on_button_during_a_run() -> None:
    page = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    run_box = page.index("if (study.running.length) return")
    go_on = page.index('id: "go-on"')
    waiting = page.index("if (waiting.length) return")
    assert waiting < run_box < go_on, (
        "a decision first, then the run in progress, and only then the go-on button"
    )
    assert "study.words.working" in page and "study.words.stopped" in page and "study.words.disagree" in page
    assert "chat.busy || (study.running.length && !need)" in page, (
        "the chip at the top says the same as the box"
    )


# ---- a decision, in blocks and in plain words ------------------------------------------------------------------


def test_each_waiting_decision_carries_its_reason(tmp_path: Path) -> None:
    app, session = _app()
    (tmp_path / "fresh").mkdir()
    (tmp_path / "later").mkdir()
    Kernel.create(tmp_path / "fresh", "fresh").brief_propose("research-lead", BRIEF)
    _through(tmp_path / "later", 3)
    home.remember(tmp_path / "fresh")
    home.remember(tmp_path / "later")
    fresh = _get(app, session, "/api/study?path=" + str(tmp_path / "fresh"))
    confirm = next(c for c in fresh["choices"] if c["action"] == "confirm")
    assert confirm["waiting"] and confirm["why"] == choices.WHY["confirm"]
    later = _get(app, session, "/api/study?path=" + str(tmp_path / "later"))
    assert all("why" in c for c in later["choices"])
    assert next(c for c in later["choices"] if c["action"] == "budget")["why"] == choices.WHY["budget"]
    assert later["words"]["disagree"] == "If you do not agree, write to the research lead in the box below."


def test_the_confirm_step_says_what_happens_and_names_the_two_buttons(tmp_path: Path) -> None:
    app, session = _app()
    _through(tmp_path, 3)
    home.remember(tmp_path)
    path = str(tmp_path)
    seen = _post(
        app,
        session,
        "/api/preview",
        {"path": path, "action": "budget", "fields": {"limit": 5, "unit": "experiments"}},
    )
    assert seen["explain"]["title"] == "Set the budget"
    assert seen["explain"]["lines"][0] == "You set the budget to 5 experiments."
    assert seen["explain"]["yes"] == "Set the budget to 5 experiments" and seen["explain"]["no"] == "Go back"
    done = _post(app, session, "/api/commit", {"nonce": seen["nonce"]})
    assert done["done"] == "Budget set to 5 experiments.", "the record's own sentence is unchanged"
    assert done["after"] == "The budget is 5 experiments.", (
        "no lead on this page, so the page does not say that one continues"
    )
    assert Kernel.open(tmp_path).state().budget_limit == 5


def test_the_allow_step_shows_what_is_on_the_computer_already(tmp_path: Path) -> None:
    app, session = _app()
    k = _through(tmp_path, 3)
    k.runs_set("ask")
    home.remember(tmp_path)
    job = k.job_reserve(
        "coding-team", 0, "pip install pytest no-such-package-arf", expect="the packages install"
    )
    seen = _post(
        app, session, "/api/preview", {"path": str(tmp_path), "action": "allow", "fields": {"job": job}}
    )
    note = [line for line in seen["explain"]["lines"] if line.startswith(f"Run {job}:")]
    assert (
        note
        and "Already on this computer: pytest" in note[0]
        and "Not on this computer yet: no-such-package-arf" in note[0]
    )
    assert "pip install pytest no-such-package-arf" in seen["show"]


# ---- files from the researcher ----------------------------------------------------------------------------------


def _upload(
    app: web.App, session: dict[str, str], path: str, name: str, data: bytes, **over: Any
) -> tuple[int, Any]:
    from urllib.parse import quote

    headers = {**session, "Origin": "http://" + HOST["Host"], **over.get("headers", {})}
    target = f"/api/upload?path={quote(path)}&name={quote(name)}"
    status, _, body = app.upload(
        target, headers, io.BytesIO(over.get("sent", data)), over.get("length", len(data))
    )
    return status, json.loads(body)


def test_a_file_goes_into_the_study_and_reaches_the_lead_with_the_next_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    path = str(tmp_path)
    status, got = _upload(app, session, path, "notes on RAG.pdf", b"%PDF-1.4 text")
    assert status == 200 and got == {"name": "notes on RAG.pdf", "size": 13, "folder": "researcher-files"}
    assert (tmp_path / "researcher-files" / "notes on RAG.pdf").read_bytes() == b"%PDF-1.4 text"
    status, second = _upload(app, session, path, "notes on RAG.pdf", b"another")
    assert status == 200 and second["name"] == "notes on RAG (2).pdf", (
        "a second file of the same name gets its own name"
    )
    sent: list[tuple[str, str | None]] = []
    monkeypatch.setattr(app.chats, "send", lambda p, text, prompt=None: sent.append((text, prompt)))
    _post(
        app,
        session,
        "/api/chat/send",
        {"path": path, "text": "Use these.", "files": [got["name"], second["name"]]},
    )
    shown, prompt = sent[0]
    assert shown == "Use these.\n\nFiles added: notes on RAG.pdf, notes on RAG (2).pdf"
    assert prompt and "the researcher added 2 files to the folder `researcher-files/`" in prompt
    assert (
        "notes on RAG.pdf, notes on RAG (2).pdf" in prompt
        and "Read tool" in prompt
        and "material from the researcher" in prompt
    )
    study = _get(app, session, "/api/study?path=" + path)
    assert sorted(f["name"] for f in study["given"]) == ["notes on RAG (2).pdf", "notes on RAG.pdf"]
    assert {f["size"] for f in study["given"]} == {13, 7}
    assert study["given_dir"] == "researcher-files"
    _post(app, session, "/api/chat/send", {"path": path, "text": "x", "files": ["not-there.txt"]}, expect=400)
    _post(app, session, "/api/chat/send", {"path": path, "text": "x", "files": ["../record.db"]}, expect=400)
    _post(
        app,
        session,
        "/api/chat/send",
        {"path": path, "text": "x", "files": ["../.arf/record.db"]},
        expect=400,
    )
    _post(app, session, "/api/chat/send", {"path": path, "text": "x", "files": [5]}, expect=400)
    _post(app, session, "/api/chat/send", {"path": path, "text": "x", "files": {"a.txt": 1}}, expect=400)
    _post(app, session, "/api/chat/send", {"path": path, "text": "x", "files": "a.txt"}, expect=400)


def test_many_files_are_listed_in_short_form_for_the_lead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    names = []
    for number in range(75):
        status, got = _upload(app, session, str(tmp_path), f"paper-{number:03d}.txt", b"text")
        assert status == 200
        names.append(got["name"])
    sent: list[tuple[str, str | None]] = []
    monkeypatch.setattr(app.chats, "send", lambda p, text, prompt=None: sent.append((text, prompt)))
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "The papers.", "files": names})
    assert (
        "75 files" in str(sent[0][1])
        and "and 15 more" in str(sent[0][1])
        and "paper-059.txt" in str(sent[0][1])
    )
    assert len(list((tmp_path / "researcher-files").iterdir())) == 75


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("../../.arf/record.db", "record.db"),
        ("/etc/passwd", "passwd"),
        ("..\\..\\evil.sh", "evil.sh"),
        (".hidden", "hidden"),
        ("a<b>c|d?.txt", "a_b_c_d_.txt"),
        ("", "file"),
        ("...", "file"),
        ("x" * 300 + ".csv", "x" * 120 + ".csv"),
        ("résumé (final).docx", "résumé (final).docx"),
    ],
)
def test_a_file_name_cannot_leave_the_folder(given: str, kept: str) -> None:
    assert web.App.safe_name(given) == kept


def test_a_file_never_lands_outside_its_folder(tmp_path: Path) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    record = (tmp_path / ".arf" / "record.db").read_bytes()
    status, got = _upload(app, session, str(tmp_path), "../.arf/record.db", b"overwrite")
    assert status == 200 and got["name"] == "record.db"
    assert (tmp_path / ".arf" / "record.db").read_bytes() == record, "the record of the study is untouched"
    assert (tmp_path / "researcher-files" / "record.db").read_bytes() == b"overwrite"
    assert sorted(p.name for p in tmp_path.iterdir()) == [".arf", "researcher-files"]


def test_an_upload_needs_the_page_of_this_computer_and_one_of_your_studies(tmp_path: Path) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    path = str(tmp_path)
    assert _upload(app, {"Host": HOST["Host"]}, path, "a.txt", b"x")[0] == 401, "no session"
    assert _upload(app, session, path, "a.txt", b"x", headers={"Origin": "http://evil.example"})[0] == 403
    assert _upload(app, session, path, "a.txt", b"x", headers={"Host": "evil.example"})[0] == 403
    assert _upload(app, session, str(tmp_path / "other"), "a.txt", b"x")[0] == 400, "not one of your studies"
    assert not (tmp_path / "researcher-files").exists(), "a refused upload leaves nothing"
    status, said = _upload(app, session, path, "empty.txt", b"")
    assert status == 400 and "empty" in said["error"]


def test_a_file_that_is_too_large_or_does_not_arrive_whole_leaves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    path = str(tmp_path)
    status, said = _upload(app, session, path, "cut.bin", b"1234567890", sent=b"12345")
    assert status == 400 and "did not arrive completely" in said["error"]
    assert list((tmp_path / "researcher-files").iterdir()) == []
    monkeypatch.setattr(web, "UPLOAD_LIMIT", 8)
    status, said = _upload(app, session, path, "big.bin", b"123456789")
    assert status == 400 and "larger than" in said["error"]
    monkeypatch.setattr(web, "UPLOAD_LIMIT", 10**12)
    monkeypatch.setattr(web, "DISK_FLOOR", 10**18)
    status, said = _upload(app, session, path, "big.bin", b"123456789")
    assert status == 400 and "not enough free space" in said["error"]
    assert list((tmp_path / "researcher-files").iterdir()) == []


def test_the_limits_allow_large_files_and_any_number_of_them() -> None:
    assert web.UPLOAD_LIMIT >= 2 * 1024**3, "one file may be several gigabytes"
    page = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    assert 'multiple: "multiple"' in page and "for (const file of files)" in page, (
        "any number, one after the other"
    )
    assert "body: file" in page, "the browser sends the file itself and does not read it into memory first"


def test_a_file_that_the_researcher_added_can_be_removed_and_nothing_else_can(tmp_path: Path) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    path = str(tmp_path)
    (tmp_path / "code.py").write_text("print(1)", encoding="utf-8")
    _upload(app, session, path, "a.txt", b"x")
    for bad in ("../code.py", "../.arf/record.db", ".arf", "", "nothing.txt", 5):
        _post(app, session, "/api/given/remove", {"path": path, "name": bad}, expect=400)
    assert (tmp_path / "code.py").exists() and (tmp_path / ".arf" / "record.db").exists()
    assert _post(app, session, "/api/given/remove", {"path": path, "name": "a.txt"}) == {"given": []}
    assert not (tmp_path / "researcher-files" / "a.txt").exists()


def test_a_message_can_be_files_only_but_not_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    assert 'box.value.trim() || "I added files for you."' in page
    app, session = _app()
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    _post(app, session, "/api/chat/send", {"path": str(tmp_path), "text": "  "}, expect=400)


@posix
def test_the_lead_really_gets_the_note_about_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = Path(__file__).resolve().parents[1] / "fakes" / "claude"
    monkeypatch.setenv("FAKE_ARF", str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    app, session = _app(claude=str(fake))
    Kernel.create(tmp_path, "demo")
    home.remember(tmp_path)
    path = str(tmp_path)
    assert _upload(app, session, path, "survey.pdf", b"%PDF-1.4")[0] == 200
    _post(
        app, session, "/api/chat/send", {"path": path, "text": "Here is a survey.", "files": ["survey.pdf"]}
    )
    chat = _wait(
        lambda: _chat(app, session, path),
        lambda c: not c["busy"] and any(e["who"] == "lead" for e in c["entries"]),
    )
    mine = [e["text"] for e in chat["entries"] if e["who"] == "you"]
    assert mine == ["Here is a survey.\n\nFiles added: survey.pdf"], (
        "the person sees their words and the file names"
    )
    lead = [e["text"] for e in chat["entries"] if e["who"] == "lead"][-1]
    assert "the researcher added 1 file to the folder `researcher-files/`" in lead, (
        "the lead got the longer text"
    )
