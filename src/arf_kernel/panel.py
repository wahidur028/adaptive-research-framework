"""Versioned, internal manuscript review rounds on the existing study ledger."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import kernel, permissions, research, spec
from .claims import FormatError

RECOMMENDATIONS = ("accept", "revise", "reject")
DECISIONS = ("ready", "revise", "reject")
REVIEWERS = spec.PANEL_REVIEWERS


def applies(state: kernel.State, stage: int) -> bool:
    return state.panel_mode in spec.PANEL_CHAIRS and "manuscript" in state.stages[stage]["artifacts"]


def apply(state: kernel.State, action: str, actor: str, data: dict[str, Any], seq: int) -> None:
    if action == "mode":
        state.panel_mode = data["mode"]
        state.panel_venue = data["venue"]
        state.panel_policy_seq = seq
    elif action == "open":
        state.rounds.append({**data, "reviews": {}, "rechecks": {}, "response": "", "decision": {}})
    else:
        current = state.rounds[-1]
        if action in ("review", "recheck"):
            current[action + "s"][actor] = data
        elif action == "respond":
            current["response"] = data["note"]
        elif action == "decide":
            current["decision"] = {**data, "by": actor}


def packet(state: kernel.State) -> dict[str, Any]:
    """Pin all registered inputs, including earlier evidence and any limited-mode blueprint."""
    return {
        "policy": state.panel_policy_seq,
        "brief": state.confirmed_version,
        "mode": state.panel_mode,
        "venue": state.panel_venue,
        "artifacts": {
            kind: {
                "path": item["path"],
                "sha256": item["sha256"],
                "version": item["version"],
                "producer": item["producer"],
                "signature": research.signature(item),
            }
            for kind, item in state.artifacts.items()
        },
        "runs": {
            key: research.digest({**job, "prerequisites": list(job["prerequisites"].values())})
            for key, job in state.jobs.items()
        },
    }


def _supplements(root: Path, names: list[str]) -> list[dict[str, str]]:
    files = []
    for name in sorted(set(names)):
        try:
            path = research.local_path(root, name)
            if issue := permissions.file_issue(root, root / name, permissions.LEAD, writing=False):
                raise kernel.KernelError(issue)
            files.append({"path": name, "sha256": research.file_digest(path)})
        except (OSError, FormatError) as exc:
            raise kernel.KernelError(f"Cannot read the review attachment {name}.") from exc
    return files


def current(state: kernel.State) -> dict[str, Any] | None:
    if not state.rounds:
        return None
    last = state.rounds[-1]
    return last if last["packet"] == packet(state) else None


def attachments_changed(root: Path, record: dict[str, Any]) -> bool:
    return bool(research.changed_inputs(root, {f["path"]: f["sha256"] for f in record["attachments"]}))


def next_step(record: dict[str, Any]) -> str:
    missing = [role for role in REVIEWERS if role not in record["reviews"]]
    if missing:
        return "Awaiting initial reviews from " + ", ".join(missing)
    if not record["response"]:
        return "Awaiting the Writing Team’s response"
    missing = [role for role in REVIEWERS if role not in record["rechecks"]]
    if missing:
        return "Awaiting follow-up reviews from " + ", ".join(missing)
    decision = record["decision"]
    if not decision:
        return f"Awaiting a decision from {record['chair']}"
    if decision["verdict"] == "ready":
        return ""
    return f"Decision recorded · {decision['verdict']}. Register a revised packet for a new review."


def blocker(root: Path, state: kernel.State) -> str:
    record = current(state)
    if record is None:
        return "The Research Lead must open a panel round on the current evidence."
    if attachments_changed(root, record):
        return "A review attachment changed. Open a new round with the current files."
    return next_step(record)


def visible(state: kernel.State) -> list[dict[str, Any]]:
    """Release first opinions and follow-ups only after each set is complete."""
    rounds = []
    for item in state.rounds:
        shown = dict(item)
        for phase in ("reviews", "rechecks"):
            if len(item[phase]) < len(REVIEWERS):
                shown[phase] = {role: {"sealed": True} for role in item[phase]}
        rounds.append(shown)
    return rounds


def summary(study: kernel.Kernel, state: kernel.State) -> dict[str, Any]:
    result: dict[str, Any] = {"mode": state.panel_mode, "venue": state.panel_venue}
    if applies(state, len(state.stages) - 1):
        record = current(state)
        stage = len(state.stages) - 1
        issue = blocker(study.root, state)
        if not state.brief_confirmed or not all(study.gate_is_current(state, n) for n in range(stage)):
            issue = "Finish the earlier checks before manuscript review."
            record = None
        elif any(kind not in state.artifacts for kind in state.stages[stage]["artifacts"]):
            issue = "Register the manuscript and all other final files before review."
        elif changes := study._artifact_changes(state, stage):
            issue = changes[0]
            record = None
        elif record and attachments_changed(study.root, record):
            record = None
        result.update(
            chair=spec.PANEL_CHAIRS[state.panel_mode],
            reviewers=list(REVIEWERS),
            current=record["id"] if record else None,
            next=issue or "Decision recorded. Check the final gate.",
        )
    return result


def _text(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 16_000:
        raise kernel.KernelError("Give a substantive review note of at most 16,000 characters.")
    return value.strip()


def open_round(study: kernel.Kernel, state: kernel.State, actor: str, names: list[str]) -> dict[str, Any]:
    if actor != permissions.LEAD:
        raise kernel.KernelError("Only the Research Lead opens the panel round.")
    prior = current(state)
    # Preserve the scope of review when refreshing changed supplements.
    if prior:
        names = [*names, *(item["path"] for item in prior["attachments"])]
    attachments = _supplements(study.root, names)
    if prior and not attachments_changed(study.root, prior):
        raise kernel.KernelError("This packet already has a round. Resume it with arf panel show.")
    package = packet(state)
    chair = spec.PANEL_CHAIRS[state.panel_mode]
    if any(entry["producer"] in {*REVIEWERS, chair} for entry in state.artifacts.values()):
        raise kernel.KernelError("A producer cannot serve on the manuscript panel for its own evidence.")
    return {
        "id": f"P{len(state.rounds) + 1}",
        "packet": package,
        "attachments": attachments,
        "digest": research.digest({"packet": package, "attachments": attachments}),
        "chair": chair,
    }


def submission(
    study: kernel.Kernel,
    state: kernel.State,
    actor: str,
    action: str,
    round_id: str,
    verdict: str,
    note: str,
    evidence: str,
) -> dict[str, Any]:
    record = current(state)
    if not record or record["id"] != round_id or attachments_changed(study.root, record):
        raise kernel.KernelError("This review round is stale. Check the packet and start a current round.")
    if record["decision"]:
        raise kernel.KernelError("This round already has a decision.")
    data = {"id": round_id, "note": _text(note)}
    if action in ("review", "recheck"):
        if actor not in REVIEWERS or actor in record[action + "s"]:
            raise kernel.KernelError("Only an assigned reviewer with an outstanding report can submit.")
        if action == "recheck" and not record["response"]:
            raise kernel.KernelError("Wait for the author response before a follow-up review.")
        if verdict not in RECOMMENDATIONS:
            raise kernel.KernelError("Choose accept, revise or reject.")
        data.update(verdict=verdict, evidence=_text(evidence))
    elif action == "respond":
        if actor != "writing-team" or record["response"] or len(record["reviews"]) != len(REVIEWERS):
            raise kernel.KernelError("The Writing Team responds once after all initial reviews.")
    elif action == "decide":
        if actor != record["chair"] or len(record["rechecks"]) != len(REVIEWERS):
            raise kernel.KernelError("The assigned chair or editor decides after all follow-up reviews.")
        if verdict not in DECISIONS:
            raise kernel.KernelError("Choose ready, revise or reject.")
        if verdict == "ready" and any(
            f["status"] == "open" and f["severity"] in spec.BLOCKING_SEVERITIES
            for f in state.findings.values()
        ):
            raise kernel.KernelError("Resolve all open critical and major findings first.")
        data.update(verdict=verdict, evidence=_text(evidence))
    else:
        raise kernel.KernelError("Unknown panel action.")
    return data
