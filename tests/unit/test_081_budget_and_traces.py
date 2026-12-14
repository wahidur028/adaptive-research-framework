"""Regression tests for budget repair and optional study-local trace export."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from test_kernel import _through
from test_web import _app, _get, _post

from arf_kernel import home, tracing
from arf_kernel.kernel import Kernel, KernelError
from arf_kernel.trace_export import main


def test_preview_rejects_invalid_budget_and_preserves_old_records(tmp_path: Path) -> None:
    kernel = _through(tmp_path, 3)
    home.remember(tmp_path)
    old_gate = kernel.state().gates.copy()
    legacy = kernel._emit("budget.set", "user", "researcher", {"limit": 2, "unit": "1"})
    app, session = _app()
    path = str(tmp_path)
    page = _get(app, session, f"/api/study?path={path}")
    assert page["budget"] == {"limit": 2, "unit": "1", "committed": 0}
    assert page["budget_issue"]
    choice = next(choice for choice in page["choices"] if choice["action"] == "budget")
    assert choice["waiting"] and choice["label"] == "Fix the budget"
    units = dict(choice["fields"][1]["options"])
    assert units["minutes"] == "Elapsed minutes" and units["cpu-minutes"] == "CPU-minutes"
    assert "1" not in units
    with pytest.raises(KernelError, match="valid unit"):
        kernel.job_reserve("experiment-team", 1, "true", expect="a result")
    for limit, unit in (
        (2, "1"),
        (2, "not-a-unit"),
        (2, ""),
        (2.9, "minutes"),
        (True, "minutes"),
        (0, "minutes"),
    ):
        refused = _post(
            app,
            session,
            "/api/preview",
            {"path": path, "action": "budget", "fields": {"limit": limit, "unit": unit}},
            expect=400,
        )
        assert refused["error"].startswith("Please")
    assert kernel.store.head().hash == legacy.hash
    seen = _post(
        app,
        session,
        "/api/preview",
        {"path": path, "action": "budget", "fields": {"limit": 1000, "unit": "CPU-minutes"}},
    )
    assert seen["explain"]["yes"] == "Set the budget to 1,000 cpu-minutes"
    assert kernel.store.head().hash == legacy.hash
    _post(app, session, "/api/commit", {"nonce": seen["nonce"]})
    assert kernel.state().budget_unit == "cpu-minutes"
    assert kernel.state().gates == old_gate
    assert kernel.store.verify().ok
    assert [
        event.body["data"]["unit"] for event in kernel.store.events() if event.body["type"] == "budget.set"
    ][-2:] == [
        "1",
        "cpu-minutes",
    ]
    assert kernel.job_reserve("experiment-team", 1, "true", expect="a result") == "J1"


def test_invalid_cli_budget_and_legacy_unit_with_existing_cost(tmp_path: Path) -> None:
    kernel = _through(tmp_path, 3)
    with pytest.raises(KernelError, match="choose a unit"):
        kernel.budget_set(2, "1")
    kernel.budget_set(40, "lab credits")
    job = kernel.job_reserve("experiment-team", 1, "true", expect="a result")
    with pytest.raises(KernelError, match="keep the current budget unit"):
        kernel.budget_set(40, "minutes")
    kernel._emit("budget.set", "user", "researcher", {"limit": 2, "unit": "1"})
    with pytest.raises(KernelError, match="Earlier runs"):
        kernel.budget_set(60, "minutes")
    with pytest.raises(KernelError, match="valid unit"):
        kernel.job_allow(job)
    assert kernel.state().jobs[job]["state"] == "reserved" and kernel.state().committed == 1


def test_conversation_trace_is_opt_in_and_isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    study = tmp_path / "private"
    study.mkdir()
    kernel = Kernel.create(study, "Private study")
    store = tracing.Traces()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "https://example.invalid")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "https://example.invalid")
    env = store._local_env()
    assert env["MLFLOW_DISABLE_TELEMETRY"] == "true"
    assert "MLFLOW_TRACKING_URI" not in env and "OTEL_EXPORTER_OTLP_ENDPOINT" not in env
    assert store.status(tracing.study_key(kernel))["turns"] == []
    with store.capture(str(study), "Normal history.") as turn:
        assert turn is None
    monkeypatch.setattr(store, "_install", lambda: None)
    store.configure(tracing.study_key(kernel), True)
    with store.capture(str(study), "Trace from this study") as turn:
        assert turn is not None
        turn.receive(
            {
                "type": "assistant",
                "parent_tool_use_id": "team",
                "message": {
                    "content": [
                        {"type": "thinking", "thinking": "excluded content"},
                        {"type": "text", "text": "Team reply"},
                    ]
                },
            }
        )
        turn.write({"type": "exit", "code": 0}, final=True)
    saved = store.status(tracing.study_key(kernel))["turns"][0]
    second = tmp_path / "second"
    second.mkdir()
    another = Kernel.create(second, "A different study")
    with pytest.raises(FileNotFoundError):
        store.read(tracing.study_key(another), saved["id"])
    assert store.read(tracing.study_key(kernel), saved["id"])[1]["content"] == [
        {"type": "text", "text": "Team reply"}
    ]
    if os.name == "posix":
        assert store.directory(tracing.study_key(kernel)).stat().st_mode & 0o077 == 0
    store.configure(tracing.study_key(kernel), False)
    with store.capture(str(study), "After turning tracing off.") as turn:
        assert turn is None


def test_mlflow_writes_and_reads_nested_spans(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MLFLOW_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false")
    mlflow = pytest.importorskip("mlflow")
    if mlflow.__version__ != tracing.MLFLOW_VERSION:
        pytest.skip("uses the same MLflow version as ARF")
    root = tmp_path / "mlflow"
    folder = root / "studies" / "test-study"
    folder.mkdir(parents=True)
    raw = folder / "1d45217a567b4c48a20c5db3fbcac346.jsonl"
    with raw.open("w", encoding="utf-8") as stream:
        turn = tracing.Turn(stream)
        turn.write({"type": "prompt", "text": "Review the protocol"})
        turn.receive(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Agent",
                            "id": "team",
                            "input": {"subagent_type": "design-reviewer"},
                        }
                    ]
                },
            }
        )
        turn.receive(
            {
                "type": "assistant",
                "parent_tool_use_id": "team",
                "message": {"content": [{"type": "text", "text": "Protocol reviewed"}]},
            }
        )
        turn.receive(
            {
                "type": "user",
                "message": {
                    "content": [{"type": "tool_result", "tool_use_id": "team", "content": "Review complete"}]
                },
            }
        )
        turn.write({"type": "exit", "code": 0}, final=True)
    main(root)
    marker = raw.with_suffix(".mlflow")
    first = marker.read_text(encoding="utf-8")
    marker.unlink()
    main(root)
    assert marker.read_text(encoding="utf-8") == first
    trace = mlflow.MlflowClient(tracking_uri=f"sqlite:///{root / 'mlflow.db'}").get_trace(
        first.strip(), display=False
    )
    team, reply = trace.data.spans[1:]
    assert "design-reviewer" in team.name and reply.parent_id == team.span_id
    assert reply.outputs == "Protocol reviewed"
