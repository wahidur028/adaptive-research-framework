"""A researcher can remove a complete managed study or just its conversation."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from test_continuity import NOTE
from test_study_types import REVIEW, _complete
from test_web import HOST, _app, _get, _post, _study

from arf_kernel import continuity, home, memory, tasks, trace_export, tracing
from arf_kernel.kernel import Kernel

URL = "/api/history-action"


@pytest.fixture
def sample(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, dict[str, str], str]:
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    app, h = _app()
    path = _post(app, h, "/api/new-study", {"name": "Example"})["path"]
    app.chats._save(path, {"session": "native", "entries": [{"text": "private chat", "who": "lead"}]})
    return app, h, path


def commit(sample: Any, action: str, *, typed: str = "Example", expect: int = 200) -> Any:
    app, h, path = sample
    plan = _post(app, h, URL, {"path": path, "action": action})
    return _post(app, h, URL, {"nonce": plan["nonce"], "typed": typed}, expect=expect)


def test_clear_is_scoped_and_renewed(sample: Any) -> None:
    app, h, path = sample
    k = Kernel.open(path)
    memory.add(k, memory.OWNER, NOTE)
    before = k.store.head()
    old = app.chats.assistant_state(path)
    second = _post(app, h, "/api/new-study", {"name": "Other"})["path"]
    app.chats._save(second, {"entries": [{"who": "you", "text": "separate"}]})
    (Path(path) / "paper.md").write_text("keep")
    assert app.handle("POST", URL, HOST, b"{}")[0] == 401
    plan = _post(app, h, URL, {"path": path, "action": "clear"})
    assert plan["messages"] == 1
    app.chats._save(path, {"entries": [{"text": "later", "who": "lead"}]})
    _post(app, h, URL, {"nonce": plan["nonce"]}, expect=400)
    _post(app, h, URL, {"nonce": plan["nonce"]}, expect=409)
    assert app.chats.read(path, 0)["total"] == 1
    commit(sample, "clear")
    assert (Path(path) / "paper.md").read_text() == "keep"
    assert memory.query(k, memory.OWNER, "pending")["total"] == 1 and k.store.head() == before
    assert not app.chats._file(path).exists() and app.chats.read(second, 0)["total"] == 1
    assert continuity.route(k)["restart"] and old["revision"] != app.chats.assistant_state(path)["revision"]
    assert "private chat" not in memory.local(k, "handoff.md").read_text()


def test_trash_restore_and_delete_with_new_supervisor(sample: Any) -> None:
    app, h, path = sample
    root = Path(path)
    (root / "results").write_text("research")
    commit(sample, "trash")
    home.remember(root)
    assert root not in home.known() and path in home.trash()
    second, headers = _app()
    assert _get(second, headers, "/api/overview")["trash"][0]["managed"]
    commit((second, headers, path), "restore")
    assert root in home.known() and app.chats.read(path, 0)["total"] == 1
    commit(sample, "trash")
    commit(sample, "purge", typed="Incorrect", expect=400)
    plan = _post(app, h, URL, {"path": path, "action": "purge"})
    (root / "results").write_text("new files")
    _post(app, h, URL, {"nonce": plan["nonce"], "typed": "Example"}, expect=400)
    assert (root / "results").exists() and app.chats._file(path).exists()
    commit(sample, "purge")
    assert not root.exists() and not app.chats._file(path).exists() and path not in home.trash()


def test_external_study_and_live_lease(sample: Any, tmp_path: Path) -> None:
    app, h, path = sample
    lock = continuity.claim(path)
    try:
        for action in ("trash", "clear"):
            _post(app, h, URL, {"path": path, "action": action}, expect=400)
    finally:
        lock.release()
    external = tmp_path / "external"
    external.mkdir()
    _study(external)
    other = (app, h, str(external))
    commit(other, "trash")
    _post(app, h, URL, {"path": str(external), "action": "purge"}, expect=400)
    commit(other, "forget", typed="demo")
    assert (external / home.RECORD).is_file() and str(external) not in home.trash()
    assert external not in home.known()


@pytest.mark.parametrize("hazard", ["linked", "repository", "nested", "hardlink"])
def test_refuse_mixed_roots(sample: Any, tmp_path: Path, hazard: str) -> None:
    app, h, path = sample
    root = Path(path)
    outside = tmp_path / "outside"
    outside.write_text("important")
    if hazard == "linked":
        (root / "link").symlink_to(outside)
    elif hazard == "repository":
        (root / ".git").mkdir()
    elif hazard == "hardlink":
        (root / "link").hardlink_to(outside)
    else:
        (root / "nested").mkdir()
        _study(root / "nested")
    commit(sample, "trash")
    _post(app, h, URL, {"path": path, "action": "purge"}, expect=400)
    assert root.is_dir() and outside.read_text() == "important"


def test_mlflow_delete_only_one_experiment(sample: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MLFLOW_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false")
    mlflow = pytest.importorskip("mlflow")
    if mlflow.__version__ != tracing.MLFLOW_VERSION:
        pytest.skip("Requires the ARF tracing version")
    app, h, path = sample
    t = app.chats.traces
    monkeypatch.setattr(tracing.Traces, "python", property(lambda self: Path(sys.executable)))
    monkeypatch.setattr(tracing.Traces, "ready", property(lambda self: True))
    key = tracing.study_key(Kernel.open(path))
    for value in [key, "f" * 64]:
        folder = t.directory(value)
        folder.mkdir(parents=True)
        with (folder / ("a" * 32 + ".jsonl")).open("w") as stream:
            turn = tracing.Turn(stream)
            turn.write({"type": "prompt", "text": "Private"})
            turn.write({"type": "exit", "code": 0}, final=True)
    trace_export.main(t.root)
    client = mlflow.MlflowClient(tracking_uri=f"sqlite:///{t.root / 'mlflow.db'}")

    def count(value: str) -> int:
        experiment = client.get_experiment_by_name(f"ARF study {value[:16]}")
        return len(client.search_traces(locations=[experiment.experiment_id], max_results=2))

    assert count(key) == count("f" * 64) == 1
    commit(sample, "clear")
    assert not t.directory(key).exists() and count(key) == 0 and count("f" * 64) == 1


def test_completed_browser_review_can_be_cleared_restored_and_purged(sample: Any) -> None:
    app, _, path = sample
    k = Kernel.open(path)
    k.brief_propose(memory.LEAD, REVIEW)
    k.brief_confirm(1)
    k.gate_pass(memory.LEAD, 0)
    for stage in range(1, len(k.state().stages)):
        _complete(k, stage)
    assert k.pending_stage(k.state()) is None
    memory.add(k, memory.OWNER, NOTE)
    ledger = (k.root / home.RECORD).read_bytes()
    k.store.close()
    commit(sample, "clear")
    commit(sample, "trash")
    commit(sample, "restore")
    assert (Path(path) / home.RECORD).read_bytes() == ledger
    assert (Path(path) / "evidence-table.md").is_file()
    commit(sample, "trash")
    commit(sample, "purge")
    assert not Path(path).exists() and not app.chats._file(path).exists()


def test_open_reservation_and_running_task_block_removal(sample: Any, tmp_path: Path) -> None:
    app, h, _ = sample
    active = tmp_path / "active"
    active.mkdir()
    k = _study(active, 3)
    task = tasks.create(
        k, memory.LEAD, "experiment-team", "Test pilot", ["protocol"], ["plan.md"], ["review"]
    )
    tasks.update(k, "experiment-team", task, "start")
    payload = {"path": str(active), "action": "trash"}
    assert "running team tasks" in str(_post(app, h, URL, payload, expect=400))
    job = k.job_reserve("experiment-team", 1, "true", expect="Check output")
    tasks.update(k, "experiment-team", task, "block", attempt=1, note="Wait for run.", runs=[job])
    assert "reservations" in str(_post(app, h, URL, payload, expect=400))
    assert active in home.known() and str(active) not in home.trash()
