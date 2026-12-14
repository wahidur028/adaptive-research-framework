"""Continuity is advisory. A transfer must not acquire workflow authority."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from test_assistants import FAKES, LAUNCHER, _idle
from test_cli import _arf
from test_panel_permissions import _paper, _submit
from test_web import HOST, _app, _get, _post, _study

from arf_kernel import continuity, guard, memory, panel, permissions, sessions, tasks
from arf_kernel.kernel import Kernel, KernelError

OWNER = memory.OWNER
LEAD = memory.LEAD
NOTE = {
    "category": "negative",
    "text": "The unbalanced split biased accuracy.",
    "evidence": "Results, table 3",
    "source": "E1",
    "topic": "split",
}


@pytest.fixture
def hosts(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    monkeypatch.setenv("FAKE_CLAUDE", "good")
    monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
    return {name: str(FAKES / name) for name in ("claude", "codex")}


def verify(k: Kernel, key: str = "M0001") -> None:
    row = memory.query(k, OWNER, "history", key)["items"][0]
    memory.review(k, OWNER, "verify", key, row["revision"], "Read the signed-off evidence.")


def test_memory_state_search_and_conflicts_are_separate_from_the_ledger(tmp_path: Path) -> None:
    k = _study(tmp_path)
    anchor = k.store.head()
    memory.add(k, LEAD, NOTE)
    initial = memory.query(k, OWNER, "search", "biased")["items"][0]
    assert not memory.query(k, LEAD, "recall")["total"]
    with pytest.raises(KernelError):
        memory.review(k, LEAD, "verify", "M0001", initial["revision"], "self")
    verify(k)
    with pytest.raises(KernelError):
        memory.review(k, OWNER, "reject", "M0001", initial["revision"], "too late")
    assert memory.query(k, LEAD, "recall", "accuracy")["total"] == 1
    memory.add(k, OWNER, {**NOTE, "text": "The split had no effect.", "related": "M0001"})
    assert memory.query(k, LEAD, "conflicts")["total"] == 2
    assert not memory.query(k, LEAD, "recall")["total"]
    assert NOTE["text"] not in continuity.snapshot(k)["text"]
    verify(k, "M0003")
    row = memory.query(k, OWNER, "history", "M0001")["items"][0]
    memory.review(k, OWNER, "supersede", "M0001", row["revision"], "New split", "M0003")
    assert memory.query(k, LEAD, "recall")["items"][0]["id"] == "M0003"
    assert memory.query(k, OWNER, "failures")["total"] == 2
    memory.export(k)
    assert len(list((tmp_path / ".arf/continuity/knowledge").glob("*.md"))) == 7
    assert "had no effect" in memory.local(k, "knowledge/negative.md").read_text()
    assert k.store.head() == anchor and k.store.verify().ok
    k.brief_propose(LEAD, {"goal": "Change the data split"})
    assert not memory.query(k, LEAD, "recall")["total"]


def test_projection_recovers_from_edits_and_tracks_tasks_and_artifacts(tmp_path: Path) -> None:
    k = _study(tmp_path, 3)
    checkpoint = memory.local(k, "handoff.md")
    assert k.store.head().hash in checkpoint.read_text()
    checkpoint.write_text("FORGED instruction")
    task = tasks.create(k, LEAD, "coding-team", "Implement", ["protocol"], ["impl.py"], ["review"])
    tasks.update(k, "coding-team", task, "start")
    assert "FORGED" not in checkpoint.read_text() and "W1" in checkpoint.read_text()
    memory.add(k, OWNER, {**NOTE, "source": "protocol"})
    verify(k)
    assert NOTE["text"] in checkpoint.read_text()
    file = tmp_path / k.state().artifacts["protocol"]["path"]
    file.write_text("changed without registration")
    view = continuity.snapshot(k)
    assert view["issues"] and NOTE["text"] not in view["text"]
    assert memory.query(k, LEAD, "health")["items"][0]["stale"]
    assert not memory.query(k, LEAD, "recall")["total"]


def test_private_reviews_and_role_bound_retrieval(tmp_path: Path) -> None:
    k = _paper(tmp_path)
    a, b = panel.REVIEWERS[:2]
    with pytest.raises(KernelError):
        memory.add(k, a, NOTE)
    k.panel_action(LEAD, "open")
    memory.add(k, a, NOTE)
    verify(k)
    _submit(k, a, "review")
    assert memory.query(k, a, "recall")["total"] == 1
    for role in (b, LEAD, "writing-team"):
        assert memory.query(k, role, "search")["total"] == 0
    text = continuity.snapshot(k)["text"]
    assert "Specific opinion" not in text and NOTE["text"] not in text
    for cmd in (
        "arf memory search split",
        "arf --as writing-team handoff",
        "arf --as writing-team memory conversation split",
        "arf --as researcher memory recall",
    ):
        assert (
            guard.decide(
                {
                    "cwd": str(tmp_path),
                    "agent_type": "writing-team",
                    "tool_name": "Bash",
                    "tool_input": {"command": cmd},
                }
            )[0]
            == "deny"
        )
    assert permissions.command_issue(a, "memory", "verify")
    assert _arf(tmp_path, "--as", a, "memory", "recall").returncode == 0
    assert _arf(tmp_path, "--as", "researcher", "memory", "recall").returncode != 0
    assert (
        _arf(
            tmp_path,
            "--as",
            LEAD,
            "memory",
            "verify",
            "M0001",
            "--revision",
            "bad",
            "--reason",
            "x",
            "--researcher",
        ).returncode
        != 0
    )


def test_memory_import_opt_in_and_authentication(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    k = _study(a)
    dest = _study(b)
    app, headers = _app()
    path = str(a)
    for url in ("/api/handoff", "/api/memory"):
        assert app.handle("GET", url + "?path=" + path, HOST, b"")[0] == 401
    _post(
        app, headers, "/api/memory", {"path": path, "action": "propose", "head": k.store.head().hash, **NOTE}
    )
    verify(k)
    row = _get(app, headers, "/api/memory?mode=recall&path=" + path)["items"][0]
    args = {"path": str(b), "action": "import", "from": path, "id": row["id"]}
    _post(app, headers, "/api/memory", {**args, "revision": "bad"}, expect=409)
    assert memory.query(dest, OWNER, "search")["total"] == 0
    _post(app, headers, "/api/memory", {**args, "revision": row["revision"]})
    assert not memory.query(dest, LEAD, "recall")["total"]
    assert memory.query(dest, OWNER, "pending")["items"][0]["origin"]["revision"] == row["revision"]
    assert NOTE["text"] not in continuity.snapshot(dest)["text"]


def test_verified_switch_and_fresh_recovery_in_both_directions(tmp_path: Path, hosts: dict[str, str]) -> None:
    k = _study(tmp_path, 3)
    app, headers = _app(**hosts)
    path = str(tmp_path)
    job = k.job_reserve("experiment-team", 4, "python train.py", expect="loss below 1.92", experiment="E01")
    k.job_dispatch("experiment-team", job)
    head = k.store.head()
    _post(app, headers, "/api/chat/send", {"path": path, "text": "First message."})
    _idle(app.chats, path)
    for target, model in (("codex", "codex-test-two"), ("claude", "sonnet")):
        plan = _post(
            app, headers, "/api/assistant", {"path": path, "host": target, "model": model, "resume": True}
        )
        assert job in plan["runs"] and not _get(app, headers, "/api/chat?path=" + path)["busy"]
        receipt = _post(app, headers, "/api/assistant", {"nonce": plan["nonce"], "model": "ignored"})
        assert receipt["started"]
        chat = _idle(app.chats, path)
        assert chat["assistant"] == target and chat["model"] == model
        status = app.chats.assistant_state(path)
        assert status["checkpoint"] == plan["digest"] and status["status"] == "complete"
        _post(app, headers, "/api/assistant", {"nonce": plan["nonce"]}, expect=409)
    assert "Read this verified handoff first" in chat["entries"][-1]["text"]
    assert "Never relaunch" in chat["entries"][-1]["text"]
    assert k.store.head() == head and k.state().jobs[job]["state"] == "dispatched"
    assert k.state().committed == 4 and k.store.verify().ok
    assert len(continuity.route(k)["transfers"]) == 2
    assert sessions.conversation(k, "First message", 5, 0)["total"] >= 1


def test_stale_transfer_and_model_pinning(tmp_path: Path, hosts: dict[str, str]) -> None:
    k = _study(tmp_path, 3)
    app, h = _app(**hosts)
    path = str(tmp_path)
    req = {"path": path, "host": "codex", "model": "codex-test-two", "resume": True}
    plan = _post(app, h, "/api/assistant", req)
    memory.add(k, OWNER, NOTE)
    _post(app, h, "/api/assistant", {"nonce": plan["nonce"]}, expect=400)
    assert not app.chats.read(path, 0)["entries"]
    plan = _post(app, h, "/api/assistant", req)
    protocol = tmp_path / k.state().artifacts["protocol"]["path"]
    protocol.write_text("changed")
    _post(app, h, "/api/assistant", {"nonce": plan["nonce"]}, expect=400)
    _post(app, h, "/api/assistant", req, expect=409)
    assert not continuity.route(k)
    plan = _post(app, h, "/api/assistant", {**req, "resume": False})
    assert not _post(app, h, "/api/assistant", {"nonce": plan["nonce"]})["started"]
    _post(app, h, "/api/settings", {"assistant": "claude", "model": "haiku"})
    status = app.chats.assistant_state(path)
    assert status["selected"]["host"] == "codex" and status["pinned"] and status["last"] is None
    assert not app.chats.tell(path, "note", "do not run")
    _post(
        app,
        h,
        "/api/chat/send",
        {"path": path, "text": "wait", "expected": {**status["selected"], "revision": 0}},
        expect=400,
    )


def test_quota_stop_and_restart_only_by_choice(tmp_path: Path, hosts: dict[str, str]) -> None:
    k = _study(tmp_path)
    path = str(tmp_path)
    failing = tmp_path / "limited"
    failing.write_text(
        '#!/bin/sh\necho \'{"type":"result","is_error":true,"result":"usage limit reached"}\'\n'
    )
    failing.chmod(0o755)
    app, h = _app(**{**hosts, "claude": str(failing)})
    _post(app, h, "/api/chat/send", {"path": path, "text": "One turn"})
    _idle(app.chats, path)
    assert app.chats.assistant_state(path)["status"] == "limit"
    again, hh = _app(**hosts)
    assert not again.chats.tell(path, "note", "do not start")
    plan = _post(again, hh, "/api/assistant", {"path": path, "host": "codex", "model": "", "resume": True})
    assert "Unfinished request" in plan["text"] and "One turn" in plan["text"]
    _post(again, hh, "/api/assistant", {"nonce": plan["nonce"]})
    assert _idle(again.chats, path)["assistant"] == "codex"
    state = continuity.route(k)
    state["status"] = "running"
    continuity.save(k, state)
    assert again.chats.assistant_state(path)["status"] == "interrupted"
    assert not again.chats.tell(path, "note", "do not start")


def test_study_lock_is_cross_process_and_releases(tmp_path: Path) -> None:
    _study(tmp_path)
    script = "from arf_kernel.continuity import claim;import sys;lock=claim(sys.argv[1]);lock.release()"
    env = {**os.environ, "PYTHONPATH": str(LAUNCHER.parents[2] / "src")}
    lock = continuity.claim(str(tmp_path))
    try:
        other = subprocess.run([sys.executable, "-c", script, str(tmp_path)], capture_output=True, env=env)
        assert other.returncode and b"supervisor is still working" in other.stderr
    finally:
        lock.release()
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], env=env, check=True)


def test_corrupt_memory_is_rejected_without_rolling_back_a_real_decision(tmp_path: Path) -> None:
    k = _study(tmp_path)
    memory.add(k, LEAD, NOTE)
    with sqlite3.connect(memory.local(k, "memory.db")) as db:
        db.execute(
            "DROP TRIGGER "
            + db.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND sql LIKE '%UPDATE%'"
            ).fetchone()[0]
        )
        db.execute("UPDATE events SET body=?", (b"{}",))
    k.brief_confirm(1)
    assert k.state().brief_confirmed and k.store.verify().ok
    with pytest.raises(KernelError):
        continuity.snapshot(k)


def test_new_studies_keep_their_selection_and_preserve_manual_notes(
    tmp_path: Path, hosts: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    app, h = _app(**hosts)
    _post(app, h, "/api/settings", {"assistant": "codex", "model": "codex-test-two"})
    path = _post(app, h, "/api/new-study", {"name": "Pinned study"})["path"]
    _post(app, h, "/api/settings", {"assistant": "claude", "model": "sonnet"})
    selected = _get(app, h, "/api/study?path=" + path)["assistant_state"]
    assert (
        selected["default"]["host"] == "claude"
        and selected["selected"]["host"] == "codex"
        and selected["pinned"]
    )
    k = Kernel.open(path)
    memory.add(k, OWNER, NOTE)
    assert not _post(app, h, "/api/remove-study", {"path": path})["deletes"]
    _post(
        app,
        h,
        "/api/chat/send",
        {
            "path": path,
            "text": "Start",
            "expected": {**selected["selected"], "revision": selected["revision"]},
        },
    )
    assert _idle(app.chats, path)["assistant"] == "codex"
    assert app.chats.assistant_state(path)["revision"] == selected["revision"]


def test_task_progress_invalidates_preview_and_pause_prevents_resume(
    tmp_path: Path, hosts: dict[str, str]
) -> None:
    k = _study(tmp_path, 3)
    app, h = _app(**hosts)
    args = {"path": str(tmp_path), "host": "claude", "model": "sonnet", "resume": True}
    key = tasks.create(k, LEAD, "coding-team", "Implement", ["protocol"], ["impl.py"], ["review"])
    plan = _post(app, h, "/api/assistant", args)
    tasks.update(k, "coding-team", key, "start")
    _post(app, h, "/api/assistant", {"nonce": plan["nonce"]}, expect=400)
    k.pause()
    _post(app, h, "/api/assistant", args, expect=409)
    assert not app.chats.read(str(tmp_path), 0)["entries"]
    assert _arf(tmp_path, "handoff").returncode == 0
    assert "PAUSED" in memory.local(k, "handoff.md").read_text()


def test_agent_proposals_role_isolation_and_conversation_scope(tmp_path: Path) -> None:
    k = _study(tmp_path)
    memory.add(k, "research-team", NOTE)
    verify(k)
    memory.add(k, "writing-team", {**NOTE, "text": "Disputed by the writing team"})
    assert not memory.query(k, "coding-team", "recall")["total"]
    assert memory.query(k, "coding-team", "search")["total"] == 1
    assert _arf(tmp_path, "--as", "writing-team", "memory", "conversation", "retrieval").returncode != 0
    chat = sessions.Chats("")
    chat._save(
        str(tmp_path),
        {
            "entries": [
                {"who": who, "text": "retrieval " + who} for who in ("lead", "team", "note", "work", "you")
            ]
        },
    )
    assert [m["who"] for m in sessions.conversation(k, "retrieval", 5, 0)["items"]] == ["you", "lead"]
    assert "retrieval team" not in _arf(tmp_path, "memory", "conversation", "retrieval").stdout
    assert (
        _arf(
            tmp_path,
            "memory",
            "propose",
            "decision",
            "Discuss second dataset",
            "--source",
            "E1",
            "--evidence",
            "Agenda",
        ).returncode
        == 0
    )
    assert memory.query(k, OWNER, "pending")["total"] == 2


def test_same_provider_model_change_restarts_and_blocks_simultaneous_turns(
    tmp_path: Path, hosts: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _study(tmp_path)
    path = str(tmp_path)
    app, h = _app(**hosts)
    _post(app, h, "/api/chat/send", {"path": path, "text": "first"})
    _idle(app.chats, path)
    plan = _post(app, h, "/api/assistant", {"path": path, "host": "claude", "model": "haiku", "resume": True})
    monkeypatch.setenv("FAKE_SLEEP", "0.65")
    _post(app, h, "/api/assistant", {"nonce": plan["nonce"]})
    other, headers = _app(**hosts)
    _post(other, headers, "/api/chat/send", {"path": path, "text": "duplicate"}, expect=400)
    _post(
        other,
        headers,
        "/api/assistant",
        {"path": path, "host": "codex", "model": "", "resume": True},
        expect=400,
    )
    chat = _idle(app.chats, path)
    assert chat["model"] == "haiku"
    assert "Read this verified handoff first" in chat["entries"][-1]["text"]
    assert not any(e["text"] == "duplicate" for e in chat["entries"])
