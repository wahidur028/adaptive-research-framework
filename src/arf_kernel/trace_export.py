"""Private worker for exporting ARF turn files to a local MLflow SQLite store."""

from __future__ import annotations

import os
import sys
from importlib import import_module
from pathlib import Path
from typing import Any

from .files import atomic_text
from .tracing import read_events


def export(client: Any, experiment_id: str, path: Path) -> str:
    # A crash after the write may leave the local marker missing. The turn tag is stable.
    existing = client.search_traces(
        locations=[experiment_id], filter_string=f"tag.arf_turn = '{path.stem}'", max_results=1
    )
    if existing and existing[0].data.spans:
        return str(existing[0].info.trace_id)
    entries = read_events(path)
    start = entries[0]
    root = client.start_trace(
        "Research Lead turn",
        span_type="CHAIN",
        inputs={"prompt": start.get("text")},
        start_time_ns=start["at"],
        experiment_id=experiment_id,
        tags={"arf_turn": path.stem},
    )
    trace_id = root.trace_id
    tools: dict[str, Any] = {}
    finished: set[str] = set()
    result: dict[str, Any] = {}
    exit_code = None
    for event in entries[1:]:
        event_type = event["type"]
        at = event["at"]
        if event_type == "exit":
            exit_code = event.get("code")
        elif event_type == "result":
            result = {key: value for key, value in event.items() if key not in ("type", "at")}
        elif event_type == "session" and event.get("session"):
            client.set_trace_tag(trace_id, "arf_session", str(event["session"]))
        elif event_type in ("assistant", "user"):
            parent_id = event.get("parent")
            parent = tools.get(parent_id, root) if isinstance(parent_id, str) else root
            for block in event["content"]:
                if block["type"] == "tool_use":
                    identifier = block.get("id")
                    if not isinstance(identifier, str) or identifier in tools:
                        continue
                    name = str(block.get("name") or "Tool")
                    team = name in {"Agent", "Task"}
                    inputs = block.get("input")
                    role = inputs.get("subagent_type") if isinstance(inputs, dict) else None
                    tools[identifier] = client.start_span(
                        f"Team · {role}" if team and role else name,
                        trace_id,
                        parent.span_id,
                        span_type="AGENT" if team else "TOOL",
                        inputs=inputs,
                        start_time_ns=at,
                    )
                elif block["type"] == "tool_result" and block.get("tool_use_id") in tools:
                    identifier = block["tool_use_id"]
                    if identifier not in finished:
                        client.end_span(
                            trace_id,
                            tools[identifier].span_id,
                            outputs=block.get("content"),
                            status="ERROR" if block.get("is_error") else "OK",
                            end_time_ns=at,
                        )
                        finished.add(identifier)
                elif block["type"] == "text":
                    who = (
                        ("Team" if parent is not root else "Research Lead")
                        if event_type == "assistant"
                        else "User"
                    )
                    span = client.start_span(who, trace_id, parent.span_id, start_time_ns=at)
                    client.end_span(trace_id, span.span_id, outputs=block.get("text"), end_time_ns=at)
    client.end_trace(
        trace_id,
        outputs=result or {"exit_code": exit_code},
        status="ERROR" if result.get("is_error") or exit_code != 0 else "OK",
        end_time_ns=entries[-1]["at"],
    )
    # MLflow can buffer span data even with synchronous tracking writes.
    saved = client.get_trace(trace_id, display=False, flush=True)
    if not saved.data.spans:
        raise RuntimeError("MLflow did not return the exported spans")
    return str(trace_id)


def main(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    mlflow = import_module("mlflow")  # isolated optional environment

    mlflow.set_tracking_uri(f"sqlite:///{(root / 'mlflow.db').resolve()}")
    mlflow.config.enable_async_logging(False)
    client = mlflow.MlflowClient()
    errors = []
    for folder in sorted((root / "studies").iterdir()):
        ready = [
            path
            for path in sorted(folder.glob("*.jsonl"))
            if len(path.stem) == 32
            and all(char in "0123456789abcdef" for char in path.stem)
            and not path.with_suffix(".mlflow").is_file()
        ]
        if not ready:
            continue
        name = f"ARF study {folder.name[:16]}"
        experiment = client.get_experiment_by_name(name)
        experiment_id = (
            experiment.experiment_id
            if experiment
            else client.create_experiment(
                name, artifact_location=(folder / "mlflow-artifacts").resolve().as_uri()
            )
        )
        for path in ready:
            try:
                atomic_text(path.with_suffix(".mlflow"), export(client, experiment_id, path) + "\n")
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
    if errors:
        raise RuntimeError("\n".join(errors))


def clear(root: Path, key: str) -> None:
    """Only the verified study experiment in ARF's local SQLite tracking store."""
    mlflow = import_module("mlflow")

    if len(key) != 64 or any(char not in "0123456789abcdef" for char in key):
        raise ValueError("Invalid study key.")
    client = mlflow.MlflowClient(tracking_uri=f"sqlite:///{(root / 'mlflow.db').resolve()}")
    experiment = client.get_experiment_by_name(f"ARF study {key[:16]}")
    if experiment is None:
        return
    location = (root / "studies" / key / "mlflow-artifacts").absolute().as_uri()
    if experiment.artifact_location.rstrip("/") != location:
        raise ValueError("Unexpected trace store. No deletion attempted.")
    client.delete_traces(experiment_id=experiment.experiment_id, max_timestamp_millis=2**63 - 1)
    if client.search_traces(locations=[experiment.experiment_id], max_results=1):
        raise RuntimeError("The local experiment still contains traces.")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[2] == "--clear":
        clear(Path(sys.argv[1]), sys.argv[3])
    else:
        main(Path(sys.argv[1]))
