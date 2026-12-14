"""Task recovery across the installed entry point, the ledger, and the study page."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import pytest
from test_kernel import _complete, _through
from test_web import PORT

from arf_kernel import guard, home, tasks, web
from arf_kernel.kernel import RECORD_DIR, RECORD_FILE, Kernel, KernelError, file_sha256

ARF = Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf"
LEAD = "research-lead"
WRITER = "writing-team"
OUTPUT = "outputs/review.md"


def review(root: Path) -> Kernel:
    kernel = Kernel.create(root, "Review study")
    kernel.brief_propose(LEAD, {"goal": "Synthesize the checked studies", "study_type": "review"})
    kernel.brief_confirm(1)
    kernel.gate_pass(LEAD, 0)
    for stage in range(1, 7):
        _complete(kernel, stage)
    return kernel


def assign(kernel: Kernel, output: str = OUTPUT) -> str:
    return tasks.create(
        kernel,
        LEAD,
        WRITER,
        "Compare the verified literature",
        ["evidence-table"],
        [output],
        ["Disclose search coverage"],
    )


def test_a_new_process_recovers_the_same_work_and_leaves_the_ledger_untouched(tmp_path: Path) -> None:
    kernel = review(tmp_path)
    before = kernel.store.head()
    record = tmp_path / RECORD_DIR / RECORD_FILE
    data = record.read_bytes()
    assert tasks.listing(kernel, kernel.state()) == []
    # A committed study now maintains its checkpoint. Listing tasks still creates no task store.
    assert sorted(path.name for path in record.parent.iterdir()) == ["continuity", RECORD_FILE]
    projection = record.parent / "continuity"
    assert [path.name for path in projection.iterdir()] == ["handoff.md"]
    assert before.hash in (projection / "handoff.md").read_text(encoding="utf-8")
    assert record.read_bytes() == data
    kernel.store.close()

    def arf(*args: str) -> str:
        child = subprocess.run(
            [sys.executable, str(ARF), *args],
            cwd=tmp_path,
            env={**os.environ, "ARF_HOME": str(tmp_path / "app-home"), "ARF_NO_PACK": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
            check=True,
        )
        return child.stdout.strip()

    assignment = (
        "task",
        "assign",
        WRITER,
        "Compare the verified literature",
        "--input",
        "evidence-table",
        "--output",
        OUTPUT,
        "--check",
        "Disclose search coverage",
    )
    assert arf(*assignment) == arf(*assignment) == "W1"
    assert json.loads(arf("--as", WRITER, "task", "start", "W1"))["attempt"] == 1
    arf(
        "--as",
        WRITER,
        "task",
        "checkpoint",
        "W1",
        "--attempt",
        "1",
        "--note",
        "Search coverage and paper counts are saved.",
    )
    assert "Team assignments to check: W1." in arf("status")
    assert "team_tasks" not in json.loads(arf("status", "--json"))
    assert json.loads(arf("task", "list"))[0]["status"] == "running"
    recovered = json.loads(arf("task", "show", "W1"))
    assert recovered["inputs"]["evidence-table"]["sha256"] and recovered["current"]
    assert recovered["history"][-1]["note"].startswith("Search coverage")
    output = tmp_path / OUTPUT
    output.parent.mkdir()
    output.write_text("# A bounded review\n", encoding="utf-8")
    finish = ("--as", WRITER, "task", "finish", "W1", "--attempt", "1", "--note", "Read the saved draft.")
    finished = json.loads(arf(*finish))
    assert finished == json.loads(arf(*finish))
    assert finished["status"] == "produced" and finished["files"] == {OUTPUT: file_sha256(output)}
    reopened = Kernel.open(tmp_path)
    assert reopened.store.head() == before and reopened.store.verify()
    assert "manuscript" not in reopened.state().artifacts
    assert record.read_bytes() == data
    output.write_text("# An edited copy\n", encoding="utf-8")
    assert json.loads(arf("task", "show", "W1"))["issue"] == "A delivered file changed or is unavailable."


def test_retry_requires_reconciliation_and_only_one_attempt_can_start(tmp_path: Path) -> None:
    kernel = _through(tmp_path, 3)
    task = tasks.create(
        kernel, LEAD, "experiment-team", "Check the pilot", ["protocol"], [OUTPUT], ["Read run log"]
    )

    def start() -> str:
        reopened = Kernel.open(tmp_path)
        try:
            return str(tasks.update(reopened, "experiment-team", task, "start")["attempt"])
        except KernelError as exc:
            return str(exc)
        finally:
            reopened.store.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: start(), range(2)))
    assert responses.count("1") == 1
    assert any("already running" in response for response in responses)
    job = kernel.job_reserve("experiment-team", 1, "python -c 'print(1)'", expect="One printed line")
    before = kernel.store.head()
    tasks.update(
        kernel, "experiment-team", task, "block", attempt=1, note="Wait for the reserved run.", runs=[job]
    )
    with pytest.raises(KernelError, match="existing run first"):
        tasks.update(kernel, LEAD, task, "retry", attempt=1, note="Check the previous run.")
    assert kernel.store.head() == before and kernel.state().jobs[job]["state"] == "reserved"
    kernel.job_cancel("experiment-team", job)
    tasks.update(
        kernel, LEAD, task, "retry", attempt=1, note="The previous worker stopped and the run was cancelled."
    )
    assert start() == "2"
    with pytest.raises(KernelError, match="attempt number"):
        tasks.update(
            kernel, "experiment-team", task, "finish", attempt=1, note="Late return from the first worker."
        )
    saved = tasks.show(kernel, kernel.state(), task)
    assert saved["runs"] == [job] and saved["status"] == "running"


def test_task_checks_current_inputs_and_respects_paused_studies(tmp_path: Path) -> None:
    kernel = review(tmp_path)
    task = assign(kernel)
    with pytest.raises(KernelError, match="writing-team handles"):
        tasks.update(kernel, LEAD, task, "start")
    tasks.update(kernel, LEAD, task, "block", attempt=0, note="The named worker could not start.")
    tasks.update(kernel, LEAD, task, "retry", attempt=0, note="The worker is now available.")
    tasks.update(kernel, WRITER, task, "start")
    with pytest.raises(KernelError, match="missing or unreadable"):
        tasks.update(kernel, WRITER, task, "finish", attempt=1, note="Checked the output.")
    kernel.pause()
    with pytest.raises(KernelError, match="paused"):
        tasks.update(kernel, WRITER, task, "checkpoint", attempt=1, note="Attempt while paused.")
    kernel.resume()
    table = tmp_path / kernel.state().artifacts["evidence-table"]["path"]
    table.write_text("Changed evidence bytes", encoding="utf-8")
    assert not tasks.show(kernel, kernel.state(), task)["current"]
    with pytest.raises(KernelError, match="saved evidence-table file changed"):
        tasks.update(kernel, WRITER, task, "finish", attempt=1, note="The inputs changed.")
    kernel.finding_open("evidence-verifier", 4, "major", "Check the new evidence.")
    with pytest.raises(KernelError, match="earlier stage"):
        tasks.update(kernel, LEAD, task, "retry", attempt=1, note="Check the earlier stage.")


def test_task_metadata_stays_inside_the_study_and_the_page_handles_unavailable_storage(
    tmp_path: Path,
) -> None:
    kernel = review(tmp_path)
    with pytest.raises(KernelError, match="relative to the study folder"):
        assign(kernel, "../outside.md")
    with pytest.raises(KernelError, match="outside the study record"):
        assign(kernel, ".arf/private.md")
    app = web.App(PORT, claude="")
    assert "team_tasks" not in app._detail(kernel)
    task = assign(kernel)
    assert app._detail(kernel)["team_tasks"][0]["id"] == task
    path = tmp_path / RECORD_DIR / "team-tasks.db"
    path.write_bytes(b"unreadable task record")
    assert kernel.store.verify() and "team_task_issue" in app._detail(kernel)
    with pytest.raises(KernelError, match="could not be read or saved"):
        assign(kernel)
    assert path.read_bytes() == b"unreadable task record"


def test_team_work_is_readable_only_through_the_study_session(tmp_path: Path) -> None:
    kernel = review(tmp_path)
    home.remember(tmp_path)
    task = assign(kernel)
    app = web.App(PORT, claude="")
    host = {"Host": f"127.0.0.1:{PORT}"}
    endpoint = "/api/study?" + urlencode({"path": str(tmp_path)})
    assert app.handle("GET", endpoint, host, b"")[0] == 401
    _, headers, _ = app.handle("GET", f"/login?key={app.login_key()}", host, b"")
    code, _, body = app.handle("GET", endpoint, {**host, "Cookie": headers["Set-Cookie"].split(";")[0]}, b"")
    assert code == 200 and json.loads(body)["team_tasks"][0]["id"] == task


def test_setup_explains_how_to_recover_if_a_guard_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guard, "decide", lambda request: ("allow", ""))
    state, explanation, fix = web.App._guard_selftest("sh install.sh")
    assert state == "problem" and "wrong answer" in explanation and "sh install.sh" in fix
