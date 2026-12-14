"""Everything from the browser, and a list of studies that can be told apart and cleaned up.

Owner, 1 Dec 2026, after the first real use of the page: "why from the frontend it ask me to go to the
command prompt again. everything i want to control from this browser", and "there is no remove (x)
button". The owner had three studies of the same name, because "Start" stayed on the list and showed
a terminal line.

Written before the code. `test_browser.py` walks the same path in a real browser.
The sessions here are the stand-in program `tests/fakes/claude`: they show the page's plumbing, not Claude Code.
"""

import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from test_cli import _arf
from test_kernel import BRIEF, _through
from test_web import PORT, _get, _post

from arf_kernel import __version__, home, web
from arf_kernel.kernel import Kernel

ROOT = Path(__file__).resolve().parents[2]
FAKE = str(ROOT / "tests" / "fakes" / "claude")
SRC = ROOT / "src" / "arf_kernel"


@pytest.fixture(autouse=True)
def _places(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    monkeypatch.setenv("FAKE_ARF", str(ROOT / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")


def _app(**kw: Any) -> tuple[web.App, dict[str, str]]:
    app = web.App(PORT, claude=FAKE, **kw)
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


def _new(app: web.App, session: dict[str, str], name: str) -> str:
    return str(_post(app, session, "/api/new-study", {"name": name})["path"])


def _listed(app: web.App, session: dict[str, str]) -> list[dict[str, Any]]:
    return list(_get(app, session, "/api/overview")["studies"])


def _chat(app: web.App, session: dict[str, str], path: str) -> dict[str, Any]:
    return dict(_get(app, session, "/api/chat?path=" + path))


def _decide(app: web.App, session: dict[str, str], path: str, action: str, **fields: Any) -> str:
    seen = _post(app, session, "/api/preview", {"path": path, "action": action, "fields": fields})
    return str(_post(app, session, "/api/commit", {"nonce": seen["nonce"]})["done"])


# ---- a new study opens on the page -----------------------------------------------------------------


def test_a_new_study_opens_on_the_page_and_nothing_sends_the_researcher_to_a_terminal() -> None:
    app, session = _app()
    made = _post(app, session, "/api/new-study", {"name": "RAG or fine-tuning?"})
    said = json.dumps(made).lower()
    assert "terminal" not in said and "/arf:research" not in said and "claude" not in said
    assert Path(made["path"]).is_dir() and made["note"] == "Your study is ready."
    study = _get(app, session, "/api/study?path=" + made["path"])
    assert study["empty"] is True and "write your question" in study["plain"].lower()


def test_the_same_name_twice_is_refused_and_no_second_folder_is_made(tmp_path: Path) -> None:
    app, session = _app()
    _new(app, session, "Retrieval augment generation")
    again = _post(app, session, "/api/new-study", {"name": "  retrieval  Augment generation "}, expect=400)
    assert "already have a study with this name" in again["error"]
    assert len(list((tmp_path / "studies").iterdir())) == 1 and len(_listed(app, session)) == 1


def test_practice_studies_are_numbered_so_that_they_can_be_told_apart() -> None:
    app, session = _app()
    for _ in range(2):
        _post(app, session, "/api/new-study", {"name": "", "practice": True})
    assert [s["name"] for s in _listed(app, session)] == ["Practice study", "Practice study 2"]


def test_each_card_says_its_folder_its_last_change_and_whether_anything_is_in_it(tmp_path: Path) -> None:
    app, session = _app()
    first = _new(app, session, "Sleep and memory")
    (tmp_path / "with work").mkdir()
    Kernel.create(tmp_path / "with work", "With work").brief_propose("research-lead", BRIEF)
    home.remember(tmp_path / "with work")
    cards = {s["name"]: s for s in _listed(app, session)}
    fresh, used = cards["Sleep and memory"], cards["With work"]
    assert fresh["folder"] == Path(first).name == "sleep-and-memory" and used["folder"] == "with work"
    assert all(re.fullmatch(r"\d{1,2} \w{3} \d{4}, \d{2}:\d{2}", s["changed"]) for s in (fresh, used))
    assert fresh["empty"] is True and "Nothing in it yet" in fresh["plain"]
    assert used["empty"] is False and "Nothing in it yet" not in used["plain"]


# ---- removing a study ------------------------------------------------------------------------------


def test_an_empty_study_is_removed_in_two_steps_and_its_folder_is_deleted() -> None:
    app, session = _app()
    path = _new(app, session, "Started by mistake")
    first = _post(app, session, "/api/remove-study", {"path": path})
    assert (
        first["deletes"] is True and "empty folder" in first["show"] and "started-by-mistake" in first["show"]
    )
    assert Path(path).is_dir() and len(_listed(app, session)) == 1  # the first step changes nothing
    done = _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert "removed" in done["done"].lower()
    assert not Path(path).exists() and _listed(app, session) == []
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]}, expect=400)  # a yes works once


def test_a_study_with_work_leaves_the_list_and_keeps_every_file(tmp_path: Path) -> None:
    app, session = _app()
    study = tmp_path / "real work"
    study.mkdir()
    Kernel.create(study, "Real work").brief_propose("research-lead", BRIEF)
    (study / "notes.md").write_text("three months of notes", encoding="utf-8")
    home.remember(study)
    first = _post(app, session, "/api/remove-study", {"path": str(study)})
    assert first["deletes"] is False and "Nothing is deleted" in first["show"] and str(study) in first["show"]
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert _listed(app, session) == []
    assert (study / "notes.md").read_text(encoding="utf-8") == "three months of notes"
    assert Kernel.open(study).state().brief_version == 1  # the record is whole and still verifies
    home.remember(study)  # every arf command in the folder does this: the study comes back
    assert [s["name"] for s in _listed(app, session)] == ["Real work"]


def test_an_empty_record_beside_other_files_is_not_deleted() -> None:
    app, session = _app()
    path = _new(app, session, "My data lives here")
    (Path(path) / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    first = _post(app, session, "/api/remove-study", {"path": path})
    assert first["deletes"] is False
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert (Path(path) / "data.csv").is_file() and (Path(path) / home.RECORD).is_file()


def test_a_conversation_counts_as_work() -> None:
    app, session = _app()
    path = _new(app, session, "Talked about")
    _post(app, session, "/api/chat/send", {"path": path, "text": "Is sleep good for memory?"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    first = _post(app, session, "/api/remove-study", {"path": path})
    assert first["deletes"] is False
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert Path(path).is_dir()
    home.remember(Path(path))
    assert (
        _chat(app, session, path)["total"] >= 2
    )  # the conversation is still there when the study comes back


def test_removal_is_refused_for_what_is_not_a_listed_study_and_while_the_team_works(tmp_path: Path) -> None:
    app, session = _app()
    path = _new(app, session, "Busy one")
    (tmp_path / "stranger").mkdir()
    Kernel.create(tmp_path / "stranger", "not listed")
    for wrong in ("/etc", str(tmp_path), str(tmp_path / "stranger"), ""):
        _post(app, session, "/api/remove-study", {"path": wrong}, expect=400)
    _post(app, session, "/api/remove-study", {"nonce": "made-up"}, expect=400)
    _post(app, session, "/api/remove-study", {}, expect=400)
    app.chats.busy_for_test(path)
    refused = _post(app, session, "/api/remove-study", {"path": path}, expect=400)
    assert "working" in refused["error"] and Path(path).is_dir()
    assert (tmp_path / "stranger" / home.RECORD).is_file()


def test_a_yes_that_waited_too_long_removes_nothing() -> None:
    app, session = _app()
    path = _new(app, session, "Left open")
    first = _post(app, session, "/api/remove-study", {"path": path})
    _, where, deletes = app._removals[first["nonce"]]
    app._removals[first["nonce"]] = (time.time() - 1, where, deletes)  # five minutes have passed
    late = _post(app, session, "/api/remove-study", {"nonce": first["nonce"]}, expect=400)
    assert "no longer waiting" in late["error"] and Path(path).is_dir() and len(_listed(app, session)) == 1


def test_many_presses_of_start_at_once_make_one_study(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owner had three studies of one name. Eight presses arrive together here; a slow disk widens the gap."""
    app, session = _app()
    make = home.new_folder

    def slow(name: str) -> Path:
        time.sleep(0.05)
        return make(name)

    monkeypatch.setattr(home, "new_folder", slow)
    codes: list[int] = []

    def press() -> None:
        body = json.dumps({"name": "Pressed many times"}).encode()
        codes.append(app.handle("POST", "/api/new-study", session, body)[0])

    threads = [threading.Thread(target=press) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert sorted(codes) == [200] + [400] * 7
    assert len(list((tmp_path / "studies").iterdir())) == 1 and len(_listed(app, session)) == 1


def test_a_study_that_changed_after_the_first_step_is_not_removed() -> None:
    app, session = _app()
    path = _new(app, session, "Changed meanwhile")
    first = _post(app, session, "/api/remove-study", {"path": path})
    assert first["deletes"] is True
    Kernel.open(Path(path)).brief_propose("research-lead", BRIEF)  # the team wrote into it in between
    refused = _post(app, session, "/api/remove-study", {"nonce": first["nonce"]}, expect=400)
    assert "changed" in refused["error"]
    assert (Path(path) / home.RECORD).is_file() and len(_listed(app, session)) == 1


def test_removal_does_not_follow_a_link_out_of_the_study(tmp_path: Path) -> None:
    app, session = _app()
    path = Path(_new(app, session, "Linked record"))
    elsewhere = tmp_path / "elsewhere"
    (path / ".arf").rename(elsewhere)
    (path / ".arf").symlink_to(elsewhere, target_is_directory=True)
    first = _post(app, session, "/api/remove-study", {"path": str(path)})
    assert first["deletes"] is False
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert (elsewhere / "record.db").is_file() and (path / ".arf").is_symlink()
    whole = Path(_new(app, session, "Whole folder linked"))
    moved = tmp_path / "moved"
    whole.rename(moved)
    whole.symlink_to(moved, target_is_directory=True)
    first = _post(app, session, "/api/remove-study", {"path": str(whole)})
    assert first["deletes"] is False
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert (moved / home.RECORD).is_file()


def test_a_broken_record_does_not_break_the_list_and_can_be_taken_off_it(tmp_path: Path) -> None:
    app, session = _app()
    good = _new(app, session, "Good one")
    bad = Path(_new(app, session, "Broken one"))
    (bad / home.RECORD).write_bytes(b"this is not a record")
    cards = {s["folder"]: s for s in _listed(app, session)}
    assert "damaged" in cards["broken-one"] and cards["good-one"]["name"] == "Good one"
    status, _, body = app.handle("GET", f"/api/study?path={bad}", session, b"")
    assert status == 400 and b"cannot be read" in body
    _new(app, session, "A third one")  # a broken record does not stop a new study either
    first = _post(app, session, "/api/remove-study", {"path": str(bad)})
    assert first["deletes"] is False and "cannot be read" in first["show"]
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    assert (bad / home.RECORD).read_bytes() == b"this is not a record"
    assert (
        sorted(s["folder"] for s in _listed(app, session)) == ["a-third-one", "good-one"]
        and Path(good).is_dir()
    )


def test_a_study_taken_off_the_list_can_be_put_back_on_the_page(tmp_path: Path) -> None:
    app, session = _app()
    study = tmp_path / "kept"
    study.mkdir()
    Kernel.create(study, "Kept").brief_propose("research-lead", BRIEF)
    home.remember(study)
    first = _post(app, session, "/api/remove-study", {"path": str(study)})
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]})
    seen = _get(app, session, "/api/overview")
    assert seen["studies"] == [] and seen["removed"] == [{"path": str(study), "folder": "kept"}]
    _post(app, session, "/api/restore-study", {"path": "/etc"}, expect=400)
    _post(app, session, "/api/restore-study", {"path": str(study)})
    seen = _get(app, session, "/api/overview")
    assert [s["name"] for s in seen["studies"]] == ["Kept"] and seen["removed"] == []
    _post(app, session, "/api/restore-study", {"path": str(study)}, expect=400)  # not off the list any more
    _post(app, session, "/api/remove-study", {"nonce": first["nonce"]}, expect=400)  # the old yes is used up
    assert [s["name"] for s in _get(app, session, "/api/overview")["studies"]] == ["Kept"]


# ---- the page says honestly what happens now -----------------------------------------------------------


def test_the_page_says_whether_the_team_works_right_now(tmp_path: Path) -> None:
    app, session = _app()
    _through(tmp_path, 1)
    home.remember(tmp_path)
    path = str(tmp_path)
    idle = _get(app, session, "/api/study?path=" + path)
    assert idle["workflow"] == "WORKING" and idle["busy"] is False
    assert idle["plain"] == "The team stopped. It waits for you to continue." and idle["running"] == []
    app.chats.busy_for_test(path)
    busy = _get(app, session, "/api/study?path=" + path)
    assert busy["busy"] is True and "working now" in busy["plain"]
    assert _listed(app, session)[0]["plain"] == busy["plain"]


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_decision_on_the_page_tells_the_lead_to_go_on(tmp_path: Path) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo").brief_propose("research-lead", BRIEF)
    home.remember(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "Here is my question."})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    done = _decide(app, session, path, "confirm")
    assert "confirmed" in done
    chat = _wait(
        lambda: _chat(app, session, path),
        lambda c: not c["busy"] and sum(e["who"] == "lead" for e in c["entries"]) >= 2,
    )
    notes = [e["text"] for e in chat["entries"] if e["who"] == "note"]
    assert "You accepted the plan (version 1). The team starts the work now." in notes
    assert not any("was told" in n or "You decided on the page" in n for n in notes), (
        "the old, unclear note is gone"
    )
    lead = [e["text"] for e in chat["entries"] if e["who"] == "lead"][-1]
    assert "(resumed" in lead and "Research Framework page" in lead and "confirmed" in lead
    assert sum(e["who"] == "you" for e in chat["entries"]) == 1  # the page did not put words into your mouth


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_decision_wakes_no_one_without_a_conversation_and_a_pause_wakes_no_one_at_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = tmp_path / "calls.log"
    monkeypatch.setenv("FAKE_LOG", str(log))
    app, session = _app()
    study = tmp_path / "study"
    study.mkdir()
    Kernel.create(study, "demo").brief_propose("research-lead", BRIEF)
    home.remember(study)
    path = str(study)
    _decide(
        app, session, path, "confirm"
    )  # this study has no conversation on the page: it may run in a window
    time.sleep(0.5)
    assert not log.exists() and _chat(app, session, path)["total"] == 0
    _post(app, session, "/api/chat/send", {"path": path, "text": "hello"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    calls = len(log.read_text(encoding="utf-8").splitlines())
    _decide(app, session, path, "pause")
    time.sleep(0.5)
    assert (
        len(log.read_text(encoding="utf-8").splitlines()) == calls
    )  # a pause stops the team; it does not call it


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_a_decision_taken_while_the_team_works_reaches_the_lead_afterwards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, session = _app()
    Kernel.create(tmp_path, "demo").brief_propose("research-lead", BRIEF)
    home.remember(tmp_path)
    path = str(tmp_path)
    _post(app, session, "/api/chat/send", {"path": path, "text": "first"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    monkeypatch.setenv("FAKE_SLEEP", "1.5")
    _post(app, session, "/api/chat/send", {"path": path, "text": "second, slow"})
    _decide(app, session, path, "confirm")  # the team is still at work on "second"
    assert _chat(app, session, path)["busy"]
    monkeypatch.setenv("FAKE_SLEEP", "0")
    chat = _wait(
        lambda: _chat(app, session, path),
        lambda c: not c["busy"] and sum(e["who"] == "lead" for e in c["entries"]) >= 3,
    )
    assert "Research Framework page" in [e["text"] for e in chat["entries"] if e["who"] == "lead"][-1]


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a POSIX script")
def test_after_stop_nothing_starts_by_itself(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "calls.log"
    monkeypatch.setenv("FAKE_LOG", str(log))
    app, session = _app()
    study = tmp_path / "study"
    study.mkdir()
    Kernel.create(study, "demo").brief_propose("research-lead", BRIEF)
    home.remember(study)
    path = str(study)
    _post(app, session, "/api/chat/send", {"path": path, "text": "first"})
    _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    monkeypatch.setenv("FAKE_SLEEP", "30")
    _post(app, session, "/api/chat/send", {"path": path, "text": "a long piece of work"})
    _wait(lambda: len(log.read_text(encoding="utf-8").splitlines()), lambda n: n == 2)  # the session runs
    _decide(app, session, path, "confirm")  # kept for the lead until the work ends
    monkeypatch.setenv("FAKE_SLEEP", "0")
    _post(app, session, "/api/chat/stop", {"path": path})
    chat = _wait(lambda: _chat(app, session, path), lambda c: not c["busy"])
    time.sleep(0.5)
    assert len(log.read_text(encoding="utf-8").splitlines()) == 2 and not _chat(app, session, path)["busy"]
    assert any("You stopped the session" in e["text"] for e in chat["entries"])


# ---- reading the team's files on the page ---------------------------------------------------------------


def test_the_teams_files_can_be_read_on_the_page(tmp_path: Path) -> None:
    app, session = _app()
    k = _through(tmp_path, 2)
    home.remember(tmp_path)
    path = str(tmp_path)
    files = {f["kind"]: f for f in _get(app, session, "/api/study?path=" + path)["files"]}
    assert "claims" in files and files["claims"]["path"] == k.state().artifacts["claims"]["path"]
    got = _get(app, session, f"/api/file?path={path}&kind=claims")
    assert (
        got["text"] == (tmp_path / files["claims"]["path"]).read_text(encoding="utf-8")
        and got["cut"] is False
    )
    for wrong in ("no-such-kind", "", "../../etc/passwd"):
        status, _, _ = app.handle("GET", f"/api/file?path={path}&kind={wrong}", session, b"")
        assert status == 400
    status, _, _ = app.handle("GET", "/api/file?path=/etc&kind=claims", session, b"")
    assert status == 400


def test_a_file_that_was_swapped_for_a_link_or_is_huge_is_not_served_whole(tmp_path: Path) -> None:
    app, session = _app()
    k = _through(tmp_path, 2)
    home.remember(tmp_path)
    path = str(tmp_path)
    claims = tmp_path / k.state().artifacts["claims"]["path"]
    claims.write_text("x" * 300_000, encoding="utf-8")
    got = _get(app, session, f"/api/file?path={path}&kind=claims")
    assert got["cut"] is True and len(got["text"]) == 200_000
    secret = tmp_path.parent / "secret.txt"
    secret.write_text("not part of the study", encoding="utf-8")
    claims.unlink()
    claims.symlink_to(secret)
    status, _, body = app.handle("GET", f"/api/file?path={path}&kind=claims", session, b"")
    assert status == 400 and b"not part of the study" not in body


# ---- the setup check names the version that Claude Code holds ---------------------------------------------


class _Ran:
    def __init__(self, text: str) -> None:
        self.stdout, self.stderr, self.returncode = text, "", 0


def _plugin_check(listing: str) -> dict[str, str]:
    def run(command: list[str], **_: Any) -> _Ran:
        return _Ran(listing if "plugin" in command else "2.1.332 (Claude Code)")

    app = web.App(PORT, run=run, which=lambda name: f"/usr/bin/{name}")
    return next(c for c in app.checks() if c["id"] == "plugin")


def test_the_setup_check_names_the_plugin_version_and_reports_an_old_one() -> None:
    entry = (
        "Installed plugins:\n\n  > arf@arf-tools\n    Version: {}\n    Scope: user\n    Status: √ enabled\n"
    )
    good = _plugin_check(entry.format(__version__))
    assert good["state"] == "ok" and __version__ in good["detail"]
    old = _plugin_check(entry.format("0.3.0"))
    assert old["state"] == "problem" and "0.3.0" in old["detail"] and __version__ in old["detail"]
    assert "install.sh" in old["fix"]
    silent = _plugin_check("  > arf@arf-tools\n    Status: √ enabled\n")
    assert silent["state"] == "unknown"  # switched on, but which version is not known: never shown as working
    other = _plugin_check(
        "  > other@x\n    Version: 9.9.9\n    Status: √ enabled\n\n" + entry.format(__version__)
    )
    assert other["state"] == "ok"  # the version of another plugin is not taken for ours


# ---- the words -------------------------------------------------------------------------------------


RETIRED = (
    "Put long material into a file in the study folder",  # 0.7.0: the person adds a file on the page
    "may not run other programs",
    "must run code",
    "asking you questions in Claude Code",
    "Open a terminal and copy this line",
    "in their own terminal: they type",
    "type arf, and choose",
    "talk to the lead in a Claude Code window",
    "Or open a study in Claude Code",
    "with the exact words to type",
    "happens in Claude Code",
    "The page shows the line to start it",
)


def test_no_text_sends_the_researcher_away_from_the_page() -> None:
    """History files (change log, build log, lessons) keep the old sentences on purpose and are not read here."""
    files = [
        *SRC.glob("*.py"),
        *(SRC / "static").iterdir(),
        *(ROOT / "plugin" / "skills").rglob("*.md"),
        *(ROOT / "plugin" / "agents").glob("*.md"),
        ROOT / "README.md",
        ROOT / "install.sh",
        ROOT / "START_HERE.md",
        ROOT / "docs" / "QUICKSTART.md",
    ]
    assert len(files) > 30
    for file in files:
        text = file.read_text(encoding="utf-8")
        for phrase in RETIRED:
            assert phrase not in text, f"{file.name} still says: {phrase}"


def test_the_kernel_tells_the_lead_to_name_the_button_on_the_page(tmp_path: Path) -> None:
    assert _arf(tmp_path, "init", "demo").returncode == 0
    (tmp_path / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
    proposed = _arf(tmp_path, "brief", "propose", "brief.json").stdout
    assert "Research Framework page" in proposed and "Say yes to the plan" in proposed
    assert "terminal" not in proposed
    status = _arf(tmp_path, "status").stdout
    assert (
        'On the Research Framework page the researcher presses: "Say yes to the plan (version 1)"' in status
    )


def test_the_skill_names_the_page_for_every_decision() -> None:
    skill = (ROOT / "plugin" / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.count("Research Framework page") >= 5
    assert "From the Research Framework page" in skill  # what the lead reads after a decision on the page
    assert os.environ.get("ARF_HOME")  # each test has its own home: nothing here touched the real one
