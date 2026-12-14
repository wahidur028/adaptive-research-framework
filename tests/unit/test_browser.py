"""The page in a real browser. Headless Chrome opens it, clicks through it, and reports what a person would see.

Skipped where Chrome or Node 22 is missing. A skip is not a pass.
"""

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

import pytest
from test_kernel import BRIEF, _through, _write
from test_packs import _git, _put
from test_shelf import _entry, _lock

from arf_kernel import __version__, home, shelf, tasks, web
from arf_kernel.cli import run_folder
from arf_kernel.kernel import Kernel

DRIVER = Path(__file__).resolve().parents[1] / "browser" / "drive.mjs"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
HOSTILE = "<img src=x onerror=\"document.title='hacked'\"><script>document.title='hacked'</script>"


class _Ran:
    stdout = f"2.1.332 (Claude Code)\n  ❯ arf@arf-tools\n    Version: {__version__}\n    Status: ✔ enabled\n"
    stderr, returncode = "", 0


@pytest.mark.skipif(
    not (CHROME and shutil.which("node") and shutil.which("git")), reason="needs Chrome, Node and git"
)
def test_a_person_can_use_the_page_from_start_to_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    # Two stand-ins for further skill libraries: one free to use, one whose licence limits the use.
    ups = {}
    for name, path, skill in (
        ("method", "skills/power", "power"),
        ("limited", "research/litreview", "litreview"),
    ):
        ups[name] = tmp_path / f"{name}-upstream"
        ups[name].mkdir()
        _git(ups[name], "init", "-q", "-b", "main")
        _put(ups[name], path, skill, "A stand-in skill.")
        _git(ups[name], "add", "-A")
        _git(ups[name], "commit", "-q", "-m", "one")
    _lock(
        tmp_path,
        monkeypatch,
        _entry(ups["method"], "method", {"skills/power": ["design"]}),
        _entry(
            ups["limited"], "limited", {"research/litreview": ["idea"]}, "It is for non-commercial use only."
        ),
    )
    study = tmp_path / "demo"
    study.mkdir()
    k = Kernel.create(study, "demo")
    k.brief_propose("research-lead", BRIEF)
    k.finding_open("red-team", 0, "major", HOSTILE)  # text an agent wrote: it must show as text and never run
    home.remember(study)
    (tmp_path / "runs demo").mkdir()
    with_run = _through(tmp_path / "runs demo", 3)
    with_run.runs_set("ask")
    with_run.job_reserve(
        "experiment-team", 4, "python train.py --config lora.yaml", expect="loss below 1.92", experiment="E01"
    )
    home.remember(tmp_path / "runs demo")
    (tmp_path / "interview").mkdir()
    asking = Kernel.create(tmp_path / "interview", "Interview demo")
    asking.ask(
        "research-lead",
        "What do you want to find out?",
        ["Which system answers best", "Which system is cheapest to run"],
        why="It sets what better means.",
        recommend=1,
    )
    home.remember(tmp_path / "interview")
    (tmp_path / "in progress").mkdir()
    going = _through(tmp_path / "in progress", 3)
    job = going.job_reserve(
        "experiment-team", 4, "python train.py", expect="loss below 1.92", experiment="E01"
    )
    going.job_dispatch("experiment-team", job)
    run_folder(going, job).mkdir(parents=True, exist_ok=True)
    (run_folder(going, job) / "pid").write_text(
        str(os.getpid()), encoding="utf-8"
    )  # a live process: this test
    home.remember(tmp_path / "in progress")
    finished = tmp_path / "finished study"
    finished.mkdir()
    published = _through(finished, 6)
    draft = (
        "# Reference check example\n\nA claim cites [1]. A second sentence cites [2].\n\n## References\n\n"
    )
    draft += '[1] A. Author, "An example source," Test Journal, 2023. doi:10.1234/example\n'
    published.artifact_register("writing-team", "manuscript", _write(finished, "manuscript.md", draft))
    published.artifact_register("writing-team", "report", _write(finished, "report.md"))
    published.review_submit(
        "contribution-panel",
        published.review_request("research-lead", 7, "contribution-panel"),
        "accept",
        "ok",
    )
    published.gate_pass("research-lead", 7)
    home.remember(finished)
    decision_folder = tmp_path / "study decisions"
    decision_folder.mkdir()
    decisions = _through(decision_folder, 2)
    decisions.budget_set(60, "minutes")
    for kind in decisions.state().stages[3]["artifacts"]:
        decisions.artifact_register("architecture-team", kind, _write(decision_folder, f"{kind}.md"))
    pending_review = decisions.review_request("research-lead", 3, "design-reviewer")
    task = tasks.create(
        decisions,
        "research-lead",
        "architecture-team",
        "Check the design evidence",
        ["protocol"],
        ["outputs/design-notes.md"],
        ["Check the comparison"],
    )
    tasks.update(decisions, "research-lead", task, "block", attempt=0, note="The team is waiting for access.")
    change = decisions.change_request("research-lead", "brief", "Add the approved sensitivity check")
    decisions.change_impact("research-lead", change, "The amendment requires another check of the design.")
    home.remember(decision_folder)
    gifts = []
    for name, data in (
        ("paper one.pdf", b"%PDF-1.4 one"),
        ("data.csv", b"a,b\n1,2\n"),
        ("notes.txt", b"read this"),
    ):
        (tmp_path / name).write_bytes(data)
        gifts.append(str(tmp_path / name))

    def run(*_: Any, **__: Any) -> _Ran:
        return _Ran()

    fake = (
        Path(__file__).resolve().parents[1] / "fakes" / "claude"
    )  # a stand-in: this test is about the page, not about Claude Code
    monkeypatch.setenv("FAKE_ARF", str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf"))
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    server, app = web.make_server(
        0,
        run=run,
        which=lambda name: f"/usr/bin/{name}",
        claude=str(fake),
        codex=str(fake.with_name("codex")),
    )
    app.chats.busy_for_test(str(decision_folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    shots = Path(os.environ.get("ARF_SHOTS") or tmp_path / "shots")
    shots.mkdir(parents=True, exist_ok=True)
    try:
        url = f"http://127.0.0.1:{app.port}/login?key={app.login_key()}"
        done = subprocess.run(
            ["node", str(DRIVER), url, str(shots)],
            capture_output=True,
            text=True,
            timeout=280,
            check=False,
            env={**os.environ, "CHROME": str(CHROME), "ARF_UPLOAD_FILES": json.dumps(gifts)},
        )
    finally:
        server.shutdown()
        server.server_close()
    assert done.stdout.strip(), done.stderr
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    assert seen["ok"], seen.get("error")
    assert seen["searchWorks"] and seen["focusMode"] and seen["draftRestored"]
    assert seen["neutralLight"] and seen["neutralDark"] and seen["compactNav"]
    assert seen["homeIsDefault"] and seen["myStudiesShowsRecords"] and seen["homeFitsMobile"]
    assert all(
        phrase in seen["teamWork"]
        for phrase in (
            "Architecture team",
            "W1",
            "Blocked",
            "Check the design evidence",
            "The team is waiting for access.",
        )
    )
    assert seen["decisionButton"] == "Decide on change C1"
    assert "The amendment requires another check of the design." in seen["decisionImpact"]
    assert seen["decisionsAboveChat"] and seen["decisionsFitMobile"]
    assert seen["reconnectLink"] == "arf-open://browser" and seen["lockedResearchDataHidden"]
    after_decision = decisions.state()
    assert after_decision.changes[change]["status"] == "accepted"
    assert not after_decision.tickets[pending_review]["verdict"] and 3 not in after_decision.gates
    assert decisions.store.verify().ok
    assert "demo" in seen["studies"] and "Waiting for you: 1" in seen["studies"]
    assert (
        "The team starts the work only after you accept the plan." in seen["study"]
        and "Step 1 of 8" in seen["study"]
    )
    assert (
        HOSTILE in seen["study"]
        and seen["titleAfterHostileText"] == "Research Framework"
        and seen["scriptsInMain"] == 0
    )
    assert "goal: Test whether algorithm G" in seen["preview"]
    # A decision in plain words: why the team needs it, what happens, and two buttons that say what they do.
    assert "The team starts the work only after you accept the plan." in seen["nextBox"]
    assert "If you do not agree, write to the research lead in the box below." in seen["nextBox"]
    assert (
        "Accept the plan (version 1)" in seen["confirmBox"]
        and "If you accept the plan, the team starts the work." in seen["confirmBox"]
    )
    assert "I accept the plan" in seen["confirmBox"] and "Go back" in seen["confirmBox"]
    assert (
        "Please read this first" not in seen["confirmBox"] and "Yes, I decide this" not in seen["confirmBox"]
    )
    assert "You accepted the plan (version 1)." in seen["afterYes"]
    assert "Nothing is running" in seen["afterYes"]  # true: no session was started
    assert (
        "Allow run J1" in seen["allowBox"] and "If you do not allow it, nothing starts." in seen["allowBox"]
    )
    assert "Do not allow now" in seen["allowBox"] and "python train.py --config lora.yaml" in seen["allowBox"]
    # Files: three added, one removed again, two sent with the message and stored in the study.
    assert (
        "paper one.pdf" in seen["chips"]
        and "notes.txt" in seen["chips"]
        and "The research lead gets the files" in seen["filesState"]
    )
    assert "Here are my papers." in seen["talkWithFiles"] and "Files added:" in seen["talkWithFiles"]
    assert seen["chipsAfterSend"] == 0
    given = sorted(p.name for p in (tmp_path / "studies" / "asking" / "researcher-files").iterdir())
    assert len(given) == 2 and all(name in ("paper one.pdf", "data.csv", "notes.txt") for name in given)
    # An approved study run is in progress and needs no next decision.
    assert (
        "Study run in progress" in seen["runningBox"]
        and f"Run {job} is in progress on this computer." in seen["runningBox"]
    )
    assert (
        "You do not have to do anything now. The next step appears here when the team needs you."
        in seen["runningBox"]
    )
    assert seen["runningGoOn"] is False and seen["runningPill"] == "Study run in progress"
    assert "You can still ask the research lead" in seen["finishedNext"]
    assert seen["finishedReportLinkWorks"] is True
    assert "Conference test track" in seen["reviewRoute"] and "area-chair" in seen["reviewRoute"]
    assert published.state().panel_mode == "conference"
    assert not published.gate_is_current(published.state(), 7)
    assert seen["referenceAuditDownload"]["lookup_mode"] == "local-only"
    assert seen["referenceAuditDownload"]["unlisted_markers"] == [{"key": "2", "lines": [3]}]
    assert "Citation-link check finished" in seen["referenceAuditStatus"]
    assert seen["referenceAuditChatOpen"] is True
    assert "(resumed " in seen["finishedTalk"] and "Explain that decision." in seen["finishedTalk"]
    assert "in progress on this computer" in seen["runningCard"]
    # The next step sits right under the conversation, with the button that the lead names.
    assert "Your next step" in seen["nextStep"] and "Say yes to the plan (version 1)" in seen["nextStep"]
    assert "Read the plan first" in seen["nextStep"] and seen["nextIsUnderTalk"] is True
    # nothing waits and nothing runs: one button lets the team go on
    assert seen["goOn"] is True, f"the page showed: {seen['goOnBox']}"
    assert seen["emptySend"] == ""  # "Write your message first." does not stay on the page any more
    assert seen["modelChip"] == "Model: claude-opus-5-5"  # the model that Claude Code said it used
    assert seen["modelChoices"][0] == "Use the Claude Code default" and "Opus" in seen["modelChoices"]
    assert "sonnet" in seen["modelSaved"] and home.setting("model") == "sonnet"
    assert seen["codexModelChoices"] == ["Use the Codex default", "Codex test one", "Codex test two"]
    assert "codex-test-two" in seen["codexModelSaved"] and home.setting("codex_model") == "codex-test-two"
    assert seen["rememberedClaudeModel"] == "sonnet" and home.setting("assistant") == "claude"
    assert seen["modelAfter"] == "Model: sonnet"  # the session after the choice ran on it (stand-in)
    assert seen["width"][1] is True  # the panel stands beside the conversation, not under it
    # Further skill libraries: a limited licence is shown before the switch, and the switch takes two steps.
    assert "Not downloaded yet · The method library" in seen["moreLibraries"]
    assert "Switched off · The limited library" in seen["moreLibraries"]
    assert (
        "Free for any use." in seen["libraries"] and "It is for non-commercial use only." in seen["libraries"]
    )
    assert "Switch it on only if your use fits this licence." in seen["libraryAsk"]
    assert "I have read it" not in seen["libraryLeftOff"] and "Off" in seen["libraryLeftOff"]
    assert "In use · 1 skill" in seen["libraryOn"] and "Switched on." in seen["libraryOn"]
    assert shelf.get("litreview") is not None and not shelf.installed("method")
    assert seen["emptyAnswer"] == "Write an answer in each box."
    assert "# Project report: demo" in seen["report"]
    assert (
        "Is sleep good for memory?" in seen["talk"]
        and "Research lead" in seen["talk"]
        and "You said:" in seen["talk"]
    )
    assert "The lead looks at where the study stands" in seen["talk"]  # plain words, not a command line
    assert seen["live"].count("Works |") == 4 and "A reviewer works as a separate agent" in seen["live"]
    assert any(line.startswith("Works") for line in seen["checks"]) and any(
        line.startswith("Not known yet") for line in seen["checks"]
    )
    # Start opens the new study on the page, with the box to write in. Nothing sends the person to a terminal.
    assert "Sleep and memory" in seen["newStudy"] and "Your study is ready" in seen["newStudy"]
    assert "Ask your research question to begin." in seen["newStudy"] and seen["newStudyHasBox"] is True
    assert "terminal" not in seen["newStudy"].lower() and "/arf:research" not in seen["newStudy"]
    assert "Folder: sleep-and-memory" in seen["cards"] and "Last change:" in seen["cards"]
    assert "already have a study with this name" in seen["sameName"]
    assert "empty folder will be deleted" in seen["removeAsk"] and "sleep-and-memory" in seen["removeAsk"]
    assert seen["keptAfterNo"] is True  # "No, keep it" removes nothing
    assert "Folder: sleep-and-memory" not in seen["afterRemove"] and "was removed" in seen["afterRemove"]
    assert not (tmp_path / "studies" / "sleep-and-memory").exists()
    assert "Nothing is deleted" in seen["removeAskWork"] and "was taken off the list" in seen["afterOffList"]
    assert (study / ".arf" / "record.db").is_file() and "demo" in seen["removedList"]
    assert "demo" in seen["afterPutBack"]
    assert (
        "## C01" in seen["fileText"] and seen["fileStaysOpen"] is True
    )  # still open after the page looked again
    # A decision after the conversation exists reaches its lead, and the lead answers in the same session.
    assert "The team has your instruction. The research lead reads it now." in seen["talkAfterYes"]
    assert "(resumed" in seen["talkAfterYes"] and "From the Research Framework page" in seen["talkAfterYes"]
    assert (
        "The team has your instruction." in seen["talkAfterBack"]
    )  # the conversation is still there after the study came back
    # The interview: one question as a card, with the lead's recommendation and "Other".
    assert (
        "has a question for you" in seen["questionOnCard"] and "Waiting for you: 1" in seen["questionOnCard"]
    )
    assert "Your next step: answer question 1" in seen["question"]
    assert "What do you want to find out?" in seen["question"] and seen["optionButtons"] == 2
    assert "Why this matters: It sets what better means." in seen["question"] and "Other:" in seen["question"]
    assert (
        "The lead recommends this" in seen["question"] and seen["recommended"] == "1"
    )  # on the first answer
    answered = Kernel.open(tmp_path / "interview").state()
    assert answered.questions[0]["answer"] == {"choice": 0, "text": "Which system needs the fewest searches"}
    assert answered.web_decisions == 1
    # The lead asked through the kernel: the page shows the card and no command line. One press answers, and the lead goes on.
    assert "arf ask" not in seen["talkBeforeAnswer"]
    assert "The lead looks at what this computer has" in seen["talkBeforeAnswer"]
    assert "Which kinds of retrieval do you want to compare?" in seen["leadQuestion"]
    assert "Question 1: Which kinds of retrieval do you want to compare?" in seen["talkAfterAnswer"]
    assert "My answer: Keyword search against dense search" in seen["talkAfterAnswer"]
    assert "(resumed" in seen["talkAfterAnswer"] and "answered question Q1" in seen["talkAfterAnswer"]
    assert seen["settings"] == str(tmp_path / "studies")
    assert (
        "waits for your yes" in seen["runsBefore"]
        and "python train.py --config lora.yaml" in seen["runsBefore"]
    )
    assert "loss below 1.92" in seen["allowPreview"] and "4 gpu-hours" in seen["allowPreview"]
    assert "ready to start" in seen["runsAfter"]
    assert (
        seen["updatesBefore"] == "Turn automatic updates off"
        and seen["updatesAfter"] == "Turn automatic updates on"
    )
    assert home.setting("skills_updates") == "manual"
    assert "Not installed" in seen["library"]  # this test has no network: the card must say so plainly
    s = Kernel.open(study).state()
    assert s.brief_confirmed and s.instructions == ["use 500 trials", "seed 7"] and s.web_decisions == 3
    assert (shots / "2-study.png").stat().st_size > 10000
