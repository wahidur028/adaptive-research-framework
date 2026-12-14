"""The kernel: every decision about a project, made from the record alone.

A command is accepted only if its authority matches the table in ``spec`` and
its precondition holds in the state that the record replays to. An accepted
command becomes exactly one event. The kernel reads no clock and no network,
so the same record always gives the same state.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Concatenate, ParamSpec, TypeVar

from . import budget, claims, exposure, panel, permissions, research, spec
from .encoding import encode
from .store import Event, Store

RECORD_DIR = ".arf"
RECORD_FILE = "record.db"


class KernelError(Exception):
    """A command was refused. The message says why, in words the caller can act on."""


class _Rehearsed(Exception):  # noqa: N818  (a signal, not an error)
    """Raised in place of the append while a command is only rehearsed."""


P = ParamSpec("P")
R = TypeVar("R")


def _command(fn: Callable[Concatenate[Kernel, P], R]) -> Callable[Concatenate[Kernel, P], R]:
    """Run a command as one transaction: its checks and its event see and change one state."""

    @functools.wraps(fn)
    def run(self: Kernel, /, *args: P.args, **kwargs: P.kwargs) -> R:
        with self.store.transaction():
            return fn(self, *args, **kwargs)

    return run


@dataclass
class State:
    project: str = ""
    brief_version: int = 0
    brief: dict[str, str] = field(default_factory=dict)
    confirmed_version: int = 0
    linked_required: bool = False
    linked_confirmed: bool = False
    stage: int = 0  # the stage being worked on; len(STAGES) means the project is complete
    artifacts: dict[str, dict[str, Any]] = field(default_factory=dict)  # kind -> latest version
    panel_mode: str = "standard"
    panel_venue: str = ""
    panel_policy_seq: int = 0
    rounds: list[dict[str, Any]] = field(default_factory=list)
    tickets: dict[str, dict[str, Any]] = field(default_factory=dict)
    findings: dict[str, dict[str, Any]] = field(default_factory=dict)
    gates: dict[int, str] = field(default_factory=dict)  # stage -> root it was passed with
    budget_limit: int = 0
    budget_unit: str = ""
    jobs: dict[str, dict[str, Any]] = field(default_factory=dict)
    exposed_units: dict[str, str] = field(default_factory=dict)
    changes: dict[str, dict[str, Any]] = field(default_factory=dict)
    instructions: list[str] = field(default_factory=list)
    questions: list[dict[str, Any]] = field(
        default_factory=list
    )  # what the lead asked, each with the researcher's answer
    paused: bool = False
    closed: str = ""  # the outcome the researcher closed the project with, if any
    closed_reason: str = ""
    guard_denials: int = 0
    web_decisions: int = 0  # decisions of the researcher that came through the web page
    rules: str = spec.RULES_VERSION  # the rules this record was made under
    runs_mode: str = (
        "ask"  # "ask": the researcher allows each run; "auto": runs inside the budget start without asking
    )
    skills_used: dict[str, Any] = field(default_factory=dict)
    library_moves: list[dict[str, str]] = field(
        default_factory=list
    )  # the skill library updated itself while this study ran

    @property
    def stages(self) -> list[dict[str, Any]]:
        """The stage rules of this project's study type."""
        stages = spec.stages_for(self.brief, self.rules)
        if self.panel_mode in spec.PANEL_CHAIRS and "manuscript" in stages[-1]["artifacts"]:
            return [*stages[:-1], {**stages[-1], "accept": []}]
        return stages

    @property
    def brief_confirmed(self) -> bool:
        return self.brief_version > 0 and self.confirmed_version == self.brief_version

    @property
    def linked_evidence(self) -> bool:
        return self.linked_required or self.brief.get(research.POLICY_FIELD) == research.LINKED

    @property
    def invalid_budget(self) -> bool:
        return self.budget_limit > 0 and not budget.valid_unit(self.budget_unit)

    @property
    def committed(self) -> int:
        """Budget that is reserved, running or spent."""
        held = {"reserved": "amount", "dispatched": "amount", "settled": "actual"}
        return sum(j[held[j["state"]]] for j in self.jobs.values() if j["state"] in held)


def _apply(s: State, e: Event) -> None:
    """Fold one event into the state. Total and deterministic: no check happens here."""
    kind, actor, d = e.body["type"], e.body["actor"], e.body["data"]
    if e.body.get("via") == "web":
        s.web_decisions += 1
    if kind == "project.init":
        s.project = d["project"]
        s.linked_required = d.get(research.POLICY_FIELD) == research.LINKED
    elif kind == "brief.propose":
        s.brief_version += 1
        s.brief = dict(d["fields"])
    elif kind == "brief.confirm":
        s.confirmed_version = d["version"]
        s.linked_confirmed = s.linked_confirmed or s.linked_evidence
    elif kind == "artifact.register":
        old = s.artifacts.get(d["kind"])
        s.artifacts[d["kind"]] = {**d, "producer": actor, "version": (old["version"] + 1 if old else 1)}
        if d["kind"] == "analysis-freeze":
            s.artifacts.pop("confirmation-result", None)  # a changed analysis needs fresh confirmation
            s.artifacts.pop("claim-audit", None)  # and a fresh audit of the claims
    elif kind.startswith("panel."):
        panel.apply(s, kind.split(".")[1], actor, d, e.seq)
    elif kind == "review.request":
        s.tickets[d["ticket"]] = {**d, "reviewer": "", "verdict": ""}
    elif kind == "review.submit":
        s.tickets[d["ticket"]].update(reviewer=actor, verdict=d["verdict"], note=d["note"], submitted=e.seq)
    elif kind == "finding.open":
        s.findings[d["finding"]] = {**d, "by": actor, "status": "open"}
    elif kind == "finding.resolve":
        s.findings[d["finding"]].update(status="resolved", closed_by=actor, note=d["note"])
    elif kind == "finding.overrule":
        s.findings[d["finding"]].update(status="overruled", closed_by="researcher", note=d["reason"])
    elif kind == "gate.pass":
        s.gates[d["stage"]] = d["root"]
        s.stage = max(s.stage, d["stage"] + 1)
    elif kind == "budget.set":
        s.budget_limit, s.budget_unit = d["limit"], d["unit"]
    elif kind == "job.reserve":
        s.jobs[d["job"]] = {
            "expect": "",
            "experiment": "",
            **d,
            "state": "reserved",
            "actual": 0,
            "allowed": False,
            "results": [],
            # The approvals in force at reservation can be replayed even for old records
            # that stored only the brief and design root in the job event.
            "prerequisites": {stage: s.gates.get(stage) for stage in range(spec.DESIGN_STAGE + 1)},
        }
    elif kind == "job.allow":
        s.jobs[d["job"]]["allowed"] = True
    elif kind == "runs.mode":
        s.runs_mode = d["mode"]
    elif kind == "job.result":
        s.jobs[d["job"]]["results"].append({"name": d["name"], "value": d["value"], "note": d["note"]})
    elif kind == "library.move":
        s.library_moves.append({"from": d["from"], "to": d["to"]})
    elif kind == "skill.use":
        s.skills_used[d["skill"]] = {"commit": d["commit"], "sha256": d["sha256"]}
    elif kind == "job.dispatch":
        job = s.jobs[d["job"]]
        job["state"] = "dispatched"
        if job.get("confirmation"):
            frozen = s.artifacts["analysis-freeze"]["freeze"]
            s.exposed_units.update(dict.fromkeys(frozen["test_units"], job["confirmation"]))
    elif kind == "job.settle":
        s.jobs[d["job"]].update(state="settled", actual=d["actual"], exit_code=d["exit_code"], settled=e.seq)
    elif kind == "job.cancel":
        s.jobs[d["job"]]["state"] = "cancelled"
    elif kind == "change.request":
        s.changes[d["change"]] = {**d, "impact": "", "status": "open"}
    elif kind == "change.impact":
        s.changes[d["change"]]["impact"] = d["text"]
    elif kind == "change.decide":
        s.changes[d["change"]]["status"] = d["decision"]
    elif kind == "instruction.add":
        s.instructions.append(d["text"])
    elif kind == "question.ask":
        s.questions.append({**d, "answer": None})
    elif kind == "question.answer":
        asked = next(q for q in s.questions if q["id"] == d["question"])
        asked["answer"] = {"choice": d["choice"], "text": d["text"]}
    elif kind == "project.pause":
        s.paused = True
    elif kind == "project.resume":
        s.paused, s.closed, s.closed_reason = False, "", ""
    elif kind == "project.close":
        s.closed, s.closed_reason = d["outcome"], d["reason"]
    elif kind == "guard.deny":
        s.guard_denials += 1


def file_sha256(path: Path) -> str:
    return research.file_digest(path)


class Kernel:
    def __init__(self, root: Path, store: Store) -> None:
        self.root = root
        self.store = store
        self.store.checkpoint_root = root.resolve()
        self._rehearsing = False
        self.channel = ""

    # ---- opening -------------------------------------------------------------

    @classmethod
    def create(cls, root: str | Path, project: str, *, linked_evidence: bool = False) -> Kernel:
        root = Path(root)
        (root / RECORD_DIR).mkdir(exist_ok=True)
        kernel = cls(root, Store.create(root / RECORD_DIR / RECORD_FILE, project, spec.RULES_VERSION))
        data = {"project": project}
        if linked_evidence:
            data[research.POLICY_FIELD] = research.LINKED
        kernel._emit("project.init", "agent", "setup", data)
        return kernel

    @classmethod
    def open(cls, root: str | Path) -> Kernel:
        root = Path(root)
        return cls(root, Store.open(root / RECORD_DIR / RECORD_FILE))

    @staticmethod
    def find_root(start: str | Path) -> Path | None:
        """The nearest folder at or above ``start`` that holds a project record."""
        here = Path(start).resolve()
        for folder in (here, *here.parents):
            if (folder / RECORD_DIR / RECORD_FILE).exists():
                return folder
        return None

    # ---- the record ----------------------------------------------------------

    def state(self) -> State:
        check = self.store.verify()
        if not check:
            raise KernelError(f"the project record fails verification at event {check.seq}: {check.reason}")
        state = State(rules=self.store.rules)
        for event in self.store.events():
            _apply(state, event)
        return state

    def _emit(self, kind: str, authority: str, actor: str, data: dict[str, Any]) -> Event:
        needed = spec.AUTHORITY[kind]
        if needed != "any" and authority != needed:
            raise KernelError(f"'{kind}' needs the authority '{needed}'. It was issued with '{authority}'.")
        if not actor:
            raise KernelError("every command names its actor")
        if authority == "agent" and kind not in ("project.init", "skill.use"):
            command, _, sub = kind.partition(".")
            if issue := permissions.command_issue(actor, command, sub):
                raise KernelError(issue)
        if self._rehearsing:
            raise _Rehearsed
        body: dict[str, Any] = {"type": kind, "authority": authority, "actor": actor, "data": data}
        if self.channel and authority == "user":
            body["via"] = self.channel  # where the researcher took the decision, when not at the terminal
        return self.store.append(body)

    def rehearse(self, command: Callable[[], object]) -> None:
        """Run every check of a command and write nothing. Raises KernelError if it would be refused.

        The command line uses this so that the researcher is never asked for a code for a
        decision that cannot be recorded.
        """
        self._rehearsing = True
        try:
            command()
        except _Rehearsed:
            pass
        finally:
            self._rehearsing = False

    def _agent_may_act(self, s: State) -> None:
        if s.closed:
            raise KernelError(
                f"the project is closed ({s.closed}). The researcher can reopen it with: arf resume"
            )
        if s.paused:
            raise KernelError("the project is paused by the researcher. Only change requests are accepted.")

    # ---- roots: what a review or a gate was decided on -------------------------

    def root_of(self, s: State, stage: int) -> str:
        kinds = s.stages[stage]["artifacts"]
        content = {
            "stage": stage,
            "brief": s.brief_version,
            "confirmed": s.confirmed_version,
            "artifacts": {k: s.artifacts[k]["sha256"] for k in kinds if k in s.artifacts},
        }
        # Legacy roots depend on the raw bytes as they always did. The signature
        # of a linked artifact also includes the inputs and evidence it attests to.
        if s.linked_evidence:
            content["artifacts"] = {k: research.signature(s.artifacts[k]) for k in kinds if k in s.artifacts}
        if "manuscript" in kinds and s.panel_policy_seq:
            content["review_policy"] = s.panel_policy_seq
            if panel.applies(s, stage):
                record = panel.current(s)
                content["review_round"] = record["id"] if record else None
                content["packet"] = record["digest"] if record else None
        return hashlib.sha256(encode(content)).hexdigest()

    def gate_is_current(self, s: State, stage: int) -> bool:
        """Whether this gate's own accepted package and decisions still hold."""
        return (
            0 <= stage < len(s.stages)
            and stage in s.gates
            and s.gates[stage] == self.root_of(s, stage)
            and not self._stage_blockers(s, stage)
        )

    def gate_blockers(self, s: State, stage: int) -> list[str]:
        """Everything that still stops this stage's gate. Empty means it can pass."""
        previous = [
            f"the gate of stage {k} is not current" for k in range(stage) if not self.gate_is_current(s, k)
        ]
        return self._stage_blockers(s, stage) + previous

    def pending_stage(self, s: State) -> int | None:
        return next((stage["id"] for stage in s.stages if not self.gate_is_current(s, stage["id"])), None)

    def _stage_blockers(self, s: State, stage: int) -> list[str]:
        out: list[str] = []
        from . import checklist

        rule = s.stages[stage]
        out.extend(checklist.blockers(self, s, stage))
        if not s.brief_confirmed:
            out.append("the researcher has not confirmed the current brief (they run: arf confirm)")
        out += [f"artifact missing: {kind}" for kind in rule["artifacts"] if kind not in s.artifacts]
        now = s.artifacts.get("claims", {}).get("sha256")
        out += [
            f"the claims changed after '{kind}' was checked against them. Register '{kind}' again."
            for kind in rule["artifacts"]
            if s.artifacts.get(kind, {}).get("claims_sha", now) != now
        ]
        for kind in rule["artifacts"]:
            artifact = s.artifacts.get(kind, {})
            if (
                s.linked_evidence
                and artifact
                and kind in research.LINKED_ARTIFACTS
                and artifact.get("evidence_policy") != research.LINKED
            ):
                out.append(f"register '{kind}' again under the confirmed linked-evidence policy")
            links = artifact.get("links", {})
            for name, expected in links.get("refs", {}).items():
                if name not in s.artifacts or research.signature(s.artifacts[name]) != expected:
                    out.append(f"'{kind}' relies on an earlier version of '{name}'. Register it again.")
            for name, expected in links.get("runs", {}).items():
                if name not in s.jobs or research.run_signature(s.jobs[name]) != expected:
                    out.append(f"'{kind}' relies on earlier results from {name}. Register it again.")
        if rule.get("needs_budget") and s.budget_limit <= 0:
            out.append("the researcher has not set a budget (they run: arf budget LIMIT UNIT)")
        elif rule.get("needs_budget") and s.invalid_budget:
            out.append(budget.FIX_UNIT)
        root = self.root_of(s, stage)
        manuscript = "manuscript" in rule["artifacts"]
        if manuscript:
            out.extend(self._artifact_changes(s, stage))
            if panel.applies(s, stage) and (issue := panel.blocker(self.root, s)):
                out.append(issue)
        latest: dict[str, tuple[int, str]] = {}
        for t in s.tickets.values():
            if t["stage"] == stage and t["root"] == root and t["verdict"]:
                if t.get("evidence") and t["evidence"] != research.digest(panel.packet(s)):
                    continue
                role = t["role"]
                submitted = t.get("submitted", 0)
                if role not in latest or submitted > latest[role][0]:
                    latest[role] = (submitted, t["verdict"])
        for role in rule["accept"]:
            if latest.get(role, (0, ""))[1] != "accept":
                out.append(f"no 'accept' from {role} on the current stage package")
        for role in rule["report"]:
            if role not in latest:
                out.append(f"no report from {role} on the current stage package")
        for fid, f in sorted(s.findings.items()):
            if f["stage"] == stage and f["status"] == "open" and f["severity"] in spec.BLOCKING_SEVERITIES:
                out.append(f"open {f['severity']} finding {fid}: {f['text']}")
        return out

    def _artifact_changes(self, state: State, last: int) -> list[str]:
        root = self.root.resolve()
        changes = []
        kinds = [kind for stage in state.stages[: last + 1] for kind in stage["artifacts"]]
        for kind in (kind for kind in kinds if kind in state.artifacts):
            artifact = state.artifacts[kind]
            try:
                path = (root / artifact["path"]).resolve(strict=True)
                matches = root in path.parents and path.is_file() and file_sha256(path) == artifact["sha256"]
            except (OSError, RuntimeError, ValueError):
                matches = False
            if not matches:
                changes.append(
                    f"'{kind}' changed or is missing. Register the current file and review it again."
                )
            for name in research.changed_inputs(root, artifact.get("freeze", {}).get("inputs", {})):
                changes.append(
                    f"'{kind}' refers to changed frozen input '{name}'. Review the analysis freeze again."
                )
        return changes

    def _decision_check(self, state: State) -> None:
        from . import checklist

        checklist.decision(self, state)

    def _run_prerequisites(self, state: State) -> dict[int, str | None]:
        self._decision_check(state)
        if state.invalid_budget:
            raise KernelError(budget.FIX_UNIT)
        stages = range(spec.DESIGN_STAGE + 1)
        if not all(self.gate_is_current(state, stage) for stage in stages):
            raise KernelError("no job before the design gate: stages 0 to 3 must be passed and current")
        changes = self._artifact_changes(state, spec.DESIGN_STAGE)
        if changes:
            raise KernelError("the run's inputs changed:\n- " + "\n- ".join(changes))
        return {stage: state.gates.get(stage) for stage in stages}

    # ---- commands from the agent ----------------------------------------------

    @_command
    def brief_propose(self, actor: str, fields: dict[str, str]) -> int:
        s = self.state()
        self._agent_may_act(s)
        if not fields or not all(
            isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in fields.items()
        ):
            raise KernelError("a brief is a set of named, non-empty text fields")
        if fields.get(spec.STUDY_FIELD, "experiment") not in spec.PROFILES:
            raise KernelError(
                f"the brief field '{spec.STUDY_FIELD}' must be one of: {', '.join(spec.PROFILES)}"
            )
        allowed = spec.EXECUTION_MODES[fields.get(spec.STUDY_FIELD, "experiment")]
        if fields.get(spec.MODE_FIELD, allowed[0]) not in allowed:
            raise KernelError(
                f"the brief field '{spec.MODE_FIELD}' for this study type must be one of: {', '.join(allowed)}"
            )
        policy = fields.get(research.POLICY_FIELD)
        if s.linked_required and policy is None:
            fields = {**fields, research.POLICY_FIELD: research.LINKED}
            policy = research.LINKED
        if policy is not None and policy not in ("legacy", research.LINKED):
            raise KernelError(f"choose legacy or {research.LINKED} for {research.POLICY_FIELD}")
        if policy == research.LINKED and not spec.at_least(s.rules, "0.4"):
            raise KernelError("keep this earlier record as it is. Use linked evidence in a new study.")
        if (s.linked_required or s.linked_confirmed) and policy != research.LINKED:
            raise KernelError(
                "the confirmed study already requires linked evidence. Keep that policy in its brief."
            )
        self._emit("brief.propose", "agent", actor, {"fields": fields})
        return s.brief_version + 1

    @_command
    def artifact_register(self, actor: str, kind: str, path: str) -> dict[str, Any]:
        s = self.state()
        self._agent_may_act(s)
        owner = next((st for st in s.stages if kind in st["artifacts"]), None)
        if owner is None:
            known = ", ".join(k for st in s.stages for k in st["artifacts"])
            study = s.brief.get(spec.STUDY_FIELD, "experiment")
            raise KernelError(
                f"unknown artifact kind '{kind}' for a study of type '{study}'. Known kinds: {known}"
            )
        if owner["id"] > s.stage:
            raise KernelError(f"'{kind}' belongs to stage {owner['id']}. The project is at stage {s.stage}.")
        file = (self.root / path).resolve()
        if not file.is_file() or self.root.resolve() not in file.parents:
            raise KernelError(f"no such file inside the project: {path}")
        if kind == "confirmation-result" and "analysis-freeze" not in s.artifacts:
            raise KernelError("freeze the analysis before confirmation: register 'analysis-freeze' first")
        checked = (
            kind == "exposure-score"
            or (spec.at_least(s.rules, "0.4") and kind in ("claims", "protocol", "claim-audit"))
            or (s.linked_evidence and kind in ("analysis-freeze", "confirmation-result"))
        )
        try:
            raw = file.read_bytes() if checked else None
            digest = hashlib.sha256(raw).hexdigest() if raw is not None else file_sha256(file)
            data: dict[str, Any] = {"kind": kind, "path": path, "sha256": digest, "stage": owner["id"]}
            if raw is not None:
                text = raw.decode("utf-8")
                if kind == "exposure-score":
                    data["exposure"] = exposure.score(json.loads(text))
                else:
                    data.update(self._checked_format(s, kind, text))
                    if s.linked_evidence:
                        data["evidence_policy"] = research.LINKED
                    if "links" in data or "freeze" in data:
                        data["evidence_sha"] = research.digest(data)
        except (ValueError, OSError) as exc:
            if kind == "exposure-score":
                raise KernelError(
                    f"'{path}' is not a valid exposure record: {exc}. Start from: arf exposure template"
                ) from exc
            raise KernelError(
                f"'{path}' is not accepted as '{kind}': {exc} Start from: arf template {kind}"
            ) from exc
        self._emit("artifact.register", "agent", actor, data)
        return data

    def _checked_format(self, s: State, kind: str, text: str) -> dict[str, Any]:
        """Check a claims file, a protocol or a claim audit, and return what the record keeps of it."""
        known = s.artifacts.get("claims", {})
        if kind == "claims":
            declared = claims.check_claims(text)
            if s.linked_evidence and "supported" in declared.values():
                raise claims.FormatError(
                    "record supported conclusions with their evidence in the claim audit"
                )
            return {"claims": declared}
        if "claims" not in known:
            raise claims.FormatError(
                "the claims are not registered yet, so there is nothing to check this against"
            )
        bound: dict[str, Any] = {"claims_sha": known["sha256"]}
        if kind == "claim-audit":
            bound["audit"] = claims.check_audit(text, known["claims"])
            if s.linked_evidence:
                study = s.brief.get(spec.STUDY_FIELD, "experiment")
                bound["links"] = research.audit_links(text, s.artifacts, s.jobs, study)
        elif kind == "analysis-freeze":
            protocol = s.artifacts.get("protocol")
            if not protocol:
                raise claims.FormatError("register the experiment protocol before freezing the analysis")
            bound["freeze"] = research.freeze(self.root, text, protocol.get("experiments", {}))
            bound["brief_version"] = s.brief_version
            bound["links"] = {"refs": {"protocol": research.signature(protocol)}}
        elif kind == "confirmation-result":
            frozen = s.artifacts["analysis-freeze"]
            if "freeze" not in frozen:
                raise claims.FormatError("register a linked analysis freeze first")
            bound["links"] = research.confirmation(text, s.jobs, frozen)
        elif any("technical-spec" in stage["artifacts"] for stage in s.stages):
            bound["experiments"] = claims.check_protocol(text, known["claims"], linked=s.linked_evidence)
        return bound

    @_command
    def panel_mode_set(self, mode: str, venue: str) -> None:
        state = self.state()
        self._agent_may_act(state)
        if mode not in ("standard", *spec.PANEL_CHAIRS):
            raise KernelError("Choose standard, conference or journal review.")
        if not state.brief_confirmed or "manuscript" not in state.stages[-1]["artifacts"]:
            raise KernelError("Choose a panel after you confirm a study plan that includes a manuscript.")
        venue = "" if mode == "standard" else venue.strip()
        if mode != "standard" and not 1 <= len(venue) <= 500:
            raise KernelError("Name the target venue and track in at most 500 characters.")
        if (mode, venue) == (state.panel_mode, state.panel_venue):
            raise KernelError("This study already uses that review setting.")
        self._decision_check(state)
        self._emit("panel.mode", "user", "researcher", {"mode": mode, "venue": venue})

    @_command
    def panel_action(
        self,
        actor: str,
        action: str,
        *,
        round_id: str = "",
        verdict: str = "",
        note: str = "",
        evidence: str = "",
        attachments: list[str] | None = None,
    ) -> str:
        state = self.state()
        self._agent_may_act(state)
        stage = len(state.stages) - 1
        if not panel.applies(state, stage):
            raise KernelError("The researcher selects conference or journal review in Study settings.")
        if not all(self.gate_is_current(state, n) for n in range(stage)):
            raise KernelError("Finish the earlier checks before manuscript review.")
        if any(kind not in state.artifacts for kind in state.stages[stage]["artifacts"]):
            raise KernelError("Register all final files before manuscript review.")
        if changes := self._artifact_changes(state, stage):
            raise KernelError(changes[0])
        if action in ("open", "decide"):
            self._decision_check(state)
        if action == "open":
            data = panel.open_round(self, state, actor, attachments or [])
        else:
            data = panel.submission(self, state, actor, action, round_id, verdict, note, evidence)
        self._emit("panel." + action, "agent", actor, data)
        return str(data["id"])

    @_command
    def review_request(self, actor: str, stage: int, role: str) -> str:
        s = self.state()
        self._agent_may_act(s)
        rule = self._stage_rule(s, stage)
        if role not in rule["accept"] + rule["report"]:
            raise KernelError(f"stage {stage} has no review role '{role}'")
        missing = [k for k in rule["artifacts"] if k not in s.artifacts]
        if missing:
            raise KernelError(f"nothing to review yet. Missing: {', '.join(missing)}")
        ticket = f"T{len(s.tickets) + 1}"
        data: dict[str, Any] = {
            "ticket": ticket,
            "stage": stage,
            "role": role,
            "root": self.root_of(s, stage),
        }
        if "manuscript" in rule["artifacts"]:
            data["evidence"] = research.digest(panel.packet(s))
        if changes := self._artifact_changes(s, stage):
            raise KernelError(changes[0])
        self._emit("review.request", "agent", actor, data)
        return ticket

    @_command
    def review_submit(self, actor: str, ticket: str, verdict: str, note: str) -> None:
        s = self.state()
        self._agent_may_act(s)
        t = s.tickets.get(ticket)
        if t is None or t["verdict"]:
            raise KernelError(f"no open review ticket '{ticket}'")
        if actor != t["role"]:
            raise KernelError(f"ticket {ticket} is for '{t['role']}'. It was submitted by '{actor}'.")
        if verdict not in ("accept", "reject", "report"):
            raise KernelError("a verdict is 'accept', 'reject' or 'report'")
        self._stage_rule(s, t["stage"])
        if t.get("evidence") and t["evidence"] != research.digest(panel.packet(s)):
            raise KernelError("The manuscript evidence changed. Request a new review.")
        if t["root"] != self.root_of(s, t["stage"]):
            raise KernelError("the stage package changed after this ticket was issued. Request a new review.")
        if changes := self._artifact_changes(s, t["stage"]):
            raise KernelError(changes[0])
        producers = {
            s.artifacts[k]["producer"] for k in s.stages[t["stage"]]["artifacts"] if k in s.artifacts
        }
        if actor in producers:
            raise KernelError(f"'{actor}' produced part of this package and cannot review it")
        if verdict == "accept":
            self._decision_check(s)
        self._emit("review.submit", "agent", actor, {"ticket": ticket, "verdict": verdict, "note": note})

    @_command
    def finding_open(self, actor: str, stage: int, severity: str, text: str) -> str:
        s = self.state()
        self._stage_rule(s, stage)
        self._agent_may_act(s)
        if severity not in spec.SEVERITIES or not text.strip():
            raise KernelError(f"a finding needs a severity ({', '.join(spec.SEVERITIES)}) and a text")
        producers = sorted(
            {s.artifacts[k]["producer"] for k in s.stages[stage]["artifacts"] if k in s.artifacts}
        )
        finding = f"F{len(s.findings) + 1}"
        self._emit(
            "finding.open",
            "agent",
            actor,
            {"finding": finding, "stage": stage, "severity": severity, "text": text, "producers": producers},
        )
        return finding

    @_command
    def finding_resolve(self, actor: str, finding: str, note: str) -> None:
        s = self.state()
        self._agent_may_act(s)
        f = self._open_finding(s, finding)
        if actor in f["producers"]:
            raise KernelError(f"'{actor}' produced the work under this finding and cannot close it")
        resolver = "adjudicator"
        if f["stage"] < len(s.stages) and panel.applies(s, f["stage"]):
            resolver = spec.PANEL_CHAIRS[s.panel_mode]
        if actor not in (f["by"], resolver):
            raise KernelError(
                f"finding {finding} is closed by the role that opened it ({f['by']}) or the {resolver}"
            )
        self._emit("finding.resolve", "agent", actor, {"finding": finding, "note": note})

    @_command
    def gate_pass(self, actor: str, stage: int) -> None:
        s = self.state()
        self._agent_may_act(s)
        self._stage_rule(s, stage)
        if stage > s.stage:
            raise KernelError(f"the project is at stage {s.stage}. Stage {stage} cannot pass yet.")
        blockers = self.gate_blockers(s, stage)
        if "manuscript" not in s.stages[stage]["artifacts"]:
            blockers += self._artifact_changes(s, stage)
        if blockers:
            raise KernelError("the gate cannot pass:\n- " + "\n- ".join(blockers))
        if self.gate_is_current(s, stage):
            raise KernelError(f"the gate of stage {stage} is already passed and current")
        from . import checklist

        if remaining := checklist.blockers(self, s, stage, fresh=True):
            raise KernelError(remaining[0])
        self._emit("gate.pass", "agent", actor, {"stage": stage, "root": self.root_of(s, stage)})

    @_command
    def job_reserve(
        self,
        actor: str,
        amount: int,
        command: str,
        expect: str = "",
        experiment: str = "",
        *,
        argv: list[str] | None = None,
        inputs: list[str] | None = None,
        confirmation: bool = False,
    ) -> str:
        """Set budget aside for one run. Since rules 0.4 the team also says what it expects, before the run."""
        s = self.state()
        self._agent_may_act(s)
        new = spec.at_least(s.rules, "0.4")
        self._run_prerequisites(s)
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0 or (amount == 0 and not new):
            raise KernelError(
                "a reservation is a positive whole amount" + (", or 0 for a setup step" if new else "")
            )
        if amount > 0 and s.budget_limit <= 0:
            raise KernelError("no budget is set. The researcher runs: arf budget LIMIT UNIT")
        if s.committed + amount > s.budget_limit and amount > 0:
            raise KernelError(
                f"over budget: {s.committed} of {s.budget_limit} {s.budget_unit} is committed, and this asks for {amount} more"
            )
        if new and not expect.strip():
            raise KernelError('say what you expect from this run before it starts: --expect "..."')
        known = s.artifacts.get("protocol", {}).get("experiments", {})
        if experiment and experiment not in known:
            raise KernelError(
                f"the protocol has no experiment {experiment}. Known: {', '.join(known) or 'none'}"
            )
        extra: dict[str, Any] = {}
        if argv is not None:
            if not argv or not all(isinstance(arg, str) and "\x00" not in arg for arg in argv) or not argv[0]:
                raise KernelError("give a nonempty JSON array of command arguments")
            extra["argv"] = argv
            command = json.dumps(argv, ensure_ascii=False)
        elif not isinstance(command, str) or not command.strip() or "\x00" in command:
            raise KernelError("give a command for the run")
        if confirmation:
            if not s.linked_evidence or s.stage < 6 or "confirmation-result" in s.artifacts:
                raise KernelError("a linked confirmation needs a current analysis freeze before its result")
            freeze = s.artifacts.get("analysis-freeze", {})
            if "freeze" not in freeze:
                raise KernelError("register a linked analysis freeze before reserving a confirmation")
            extra["confirmation"] = research.signature(freeze)
            self._confirmation_preflight(s, {**extra, "experiment": experiment})
        if inputs:
            try:
                extra["inputs"] = {name: file_sha256(research.local_path(self.root, name)) for name in inputs}
            except (claims.FormatError, OSError) as exc:
                raise KernelError(str(exc)) from exc
        job = f"J{len(s.jobs) + 1}"
        approved = {"brief": s.brief_version, "design_root": s.gates[spec.DESIGN_STAGE]}
        self._emit(
            "job.reserve",
            "agent",
            actor,
            {
                "job": job,
                "amount": amount,
                "command": command,
                "approved": approved,
                "expect": expect.strip(),
                "experiment": experiment,
                **extra,
            },
        )
        return job

    @_command
    def library_moved(self, old: str, new: str) -> None:
        """Note that the skill library moved to another version while this study was open."""
        if not self.state().closed:
            self._emit("library.move", "kernel", "kernel", {"from": old, "to": new})

    @_command
    def skill_use(self, actor: str, skill: str, commit: str, sha256: str) -> None:
        """Note that a skill of the library was handed to an agent of this study. Each version is noted once."""
        s = self.state()
        if s.skills_used.get(skill, {}).get("sha256") != sha256 and not s.closed:
            self._emit("skill.use", "agent", actor, {"skill": skill, "commit": commit, "sha256": sha256})

    @_command
    def job_allow(self, job: str) -> None:
        """The researcher's yes to one run that has not started."""
        s = self.state()
        if s.invalid_budget:
            raise KernelError(budget.FIX_UNIT)
        j = s.jobs.get(job)
        if j is None or j["state"] != "reserved" or j["allowed"]:
            raise KernelError(f"no run '{job}' is waiting for your yes")
        self._decision_check(s)
        self._emit("job.allow", "user", "researcher", {"job": job})

    @_command
    def runs_set(self, mode: str) -> None:
        """How runs start: "ask" needs the researcher's yes for each run, "auto" starts them inside the budget."""
        if mode not in ("ask", "auto"):
            raise KernelError("the choice is 'ask' or 'auto'")
        if mode == "auto":
            self._decision_check(self.state())
        self._emit("runs.mode", "user", "researcher", {"mode": mode})

    @_command
    def job_result(self, actor: str, job: str, name: str, value: str, note: str) -> None:
        """Record one measured result of a run. The value is kept as text, because the record holds no floats."""
        s = self.state()
        self._agent_may_act(s)
        j = s.jobs.get(job)
        if j is None or j["state"] not in ("dispatched", "settled"):
            raise KernelError(f"job '{job}' has not run, so it has no result yet")
        if not name.strip() or not re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?%?", value.strip()):
            raise KernelError("a result is a name and a number, for example: accuracy 0.91")
        self._emit(
            "job.result",
            "agent",
            actor,
            {"job": job, "name": name.strip(), "value": value.strip(), "note": note.strip()},
        )

    @_command
    def job_dispatch(self, actor: str, job: str) -> str:
        s = self.state()
        self._agent_may_act(s)
        j = s.jobs.get(job)
        if j is None or j["state"] != "reserved":
            raise KernelError(f"job '{job}' is not waiting to start. A job starts at most once.")
        if spec.at_least(s.rules, "0.4") and not (j["allowed"] or s.runs_mode == "auto"):
            raise KernelError(
                f"run {job} waits for the researcher. They allow it on the page, or with: arf allow {job}"
            )
        self._check_job_inputs(s, j, job)
        self._decision_check(s)
        self._emit("job.dispatch", "agent", actor, {"job": job})
        return str(j["command"])

    def check_dispatched_job(self, job: str) -> dict[str, Any]:
        """Recheck an authorized launch just before the supervisor uses it."""
        s = self.state()
        self._agent_may_act(s)
        entry = s.jobs.get(job)
        if not entry or entry["state"] != "dispatched":
            raise KernelError(f"run '{job}' is not waiting for its launch")
        self._check_job_inputs(s, entry, job)
        return entry

    def _check_job_inputs(self, s: State, job: dict[str, Any], job_id: str) -> None:
        current = {"brief": s.brief_version, "design_root": s.gates.get(spec.DESIGN_STAGE, "")}
        if job["approved"] != current:
            raise KernelError(
                "the brief or the design changed after this job was reserved. Reserve it again."
            )
        if current["design_root"] and self.root_of(s, spec.DESIGN_STAGE) != current["design_root"]:
            raise KernelError(
                "the design gate changed after this job was reserved. Review it before making a new reservation."
            )
        if job["prerequisites"] != self._run_prerequisites(s):
            raise KernelError(
                "an earlier accepted stage changed after this job was reserved. Reserve it again."
            )
        changed = research.changed_inputs(self.root, job.get("inputs", {}))
        if changed:
            raise KernelError(f"reserved input changed: {', '.join(changed)}. Reserve the run again.")
        if job.get("confirmation"):
            self._confirmation_preflight(s, job, job_id)

    def _confirmation_preflight(self, s: State, job: dict[str, Any], current_job: str = "") -> None:
        frozen = s.artifacts.get("analysis-freeze", {})
        if "freeze" not in frozen or job["confirmation"] != research.signature(frozen):
            raise KernelError("the analysis freeze changed after this run was reserved")
        freeze = frozen["freeze"]
        experiment = job["experiment"]
        if experiment not in freeze["experiments"]:
            raise KernelError("choose a confirmation experiment declared in the analysis freeze")
        if (
            len(s.stages) <= 6
            or "confirmation-result" not in s.stages[6]["artifacts"]
            or not all(self.gate_is_current(s, stage) for stage in range(6))
        ):
            raise KernelError("complete the gates through investigation before confirmation")
        protocol = s.artifacts.get("protocol")
        claims = s.artifacts.get("claims", {})
        if (
            frozen.get("brief_version") != s.brief_version
            or not protocol
            or research.signature(protocol) != frozen["links"]["refs"]["protocol"]
            or frozen["claims_sha"] != claims.get("sha256")
        ):
            raise KernelError("the frozen claims or protocol changed")
        if self._artifact_changes(s, 6):
            raise KernelError("the analysis freeze or its recorded inputs changed")
        if any(
            s.exposed_units.get(unit, job["confirmation"]) != job["confirmation"]
            for unit in freeze["test_units"]
        ):
            raise KernelError("the confirmation reuses held-out units exposed by an earlier freeze")
        if any(
            name != current_job
            and entry.get("confirmation") == job["confirmation"]
            and entry["experiment"] == experiment
            and entry["state"] in ("dispatched", "settled")
            for name, entry in s.jobs.items()
        ):
            raise KernelError(f"the frozen confirmation for {experiment} was already started")

    @_command
    def job_cancel(self, actor: str, job: str) -> None:
        """Give back a reservation that will not run. A job that was started is settled, never cancelled."""
        s = self.state()
        self._agent_may_act(s)
        j = s.jobs.get(job)
        if j is None or j["state"] != "reserved":
            raise KernelError(
                f"job '{job}' cannot be cancelled: only a reservation that never started can be. "
                "A started job is settled with its actual cost."
            )
        self._emit("job.cancel", "agent", actor, {"job": job})

    @_command
    def job_settle(self, actor: str, job: str, actual: int, exit_code: int) -> None:
        s = self.state()
        j = s.jobs.get(job)
        if j is None or j["state"] != "dispatched":
            raise KernelError(f"job '{job}' is not running")
        if isinstance(actual, bool) or not isinstance(actual, int) or actual < 0:
            raise KernelError("the actual cost is a whole amount of zero or more")
        self._emit(
            "job.settle",
            "agent",
            actor,
            {"job": job, "actual": actual, "exit_code": exit_code, "overrun": actual > j["amount"]},
        )

    @_command
    def change_request(self, actor: str, klass: str, text: str) -> str:
        s = self.state()
        if klass not in spec.CHANGE_CLASSES or not text.strip():
            raise KernelError(f"a change request needs a class ({', '.join(spec.CHANGE_CLASSES)}) and a text")
        change = f"C{len(s.changes) + 1}"
        self._emit("change.request", "agent", actor, {"change": change, "class": klass, "text": text})
        return change

    @_command
    def change_impact(self, actor: str, change: str, text: str) -> None:
        s = self.state()
        if s.changes.get(change, {}).get("status") != "open" or not text.strip():
            raise KernelError(f"no open change request '{change}', or the impact note is empty")
        self._emit("change.impact", "agent", actor, {"change": change, "text": text})

    # ---- commands from the researcher -------------------------------------------

    @_command
    def brief_confirm(self, version: int) -> None:
        s = self.state()
        if s.brief_version == 0 or version != s.brief_version:
            raise KernelError(f"only the current brief can be confirmed. It is version {s.brief_version}.")
        if s.brief_confirmed:
            raise KernelError("this brief is already confirmed")
        self._decision_check(s)
        self._emit("brief.confirm", "user", "researcher", {"version": version})

    @_command
    def budget_set(self, limit: int, unit: str) -> None:
        s = self.state()
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise KernelError("Please enter a whole number greater than zero for the total limit.")
        if not budget.valid_unit(unit):
            raise KernelError(budget.CHOOSE_UNIT)
        if s.invalid_budget and s.committed:
            raise KernelError(
                "Earlier runs used the invalid budget unit. Review those runs before changing it."
            )
        if s.committed and unit.strip() != s.budget_unit.strip():
            raise KernelError("keep the current budget unit while the study has committed or spent work")
        if limit < s.committed:
            raise KernelError(
                f"{s.committed} {s.budget_unit} is already committed. The limit cannot go below that."
            )
        if limit > s.budget_limit or unit.strip() != s.budget_unit.strip():
            self._decision_check(s)
        self._emit("budget.set", "user", "researcher", {"limit": limit, "unit": unit})

    @_command
    def change_decide(self, change: str, decision: str) -> None:
        s = self.state()
        c = s.changes.get(change)
        if c is None or c["status"] != "open" or decision not in ("accepted", "dropped"):
            raise KernelError(
                f"no open change request '{change}', or the decision is not 'accepted' or 'dropped'"
            )
        if (
            decision == "accepted"
            and c["class"] in ("brief", "budget", "steer", "overrule")
            and not c["impact"]
        ):
            raise KernelError(
                "this change has no impact note yet. Ask the research lead for it before you accept."
            )
        if decision == "accepted":
            self._decision_check(s)
        self._emit("change.decide", "user", "researcher", {"change": change, "decision": decision})
        if decision == "accepted" and c["class"] in ("brief", "steer"):
            from . import checklist

            checklist.add(
                self,
                checklist.USER,
                c["text"],
                due=checklist.inferred_deadline(c["text"]),
                origin="accepted change",
            )

    @_command
    def finding_overrule(self, finding: str, reason: str) -> None:
        self._open_finding(self.state(), finding)
        if not reason.strip():
            raise KernelError("an overrule needs a reason. It goes into the report.")
        self._decision_check(self.state())
        self._emit("finding.overrule", "user", "researcher", {"finding": finding, "reason": reason})

    @_command
    def instruction_add(self, text: str) -> None:
        if not text.strip():
            raise KernelError("an instruction needs a text")
        self._emit("instruction.add", "user", "researcher", {"text": text})
        from . import checklist

        checklist.add(self, checklist.USER, text, due=checklist.inferred_deadline(text), origin="instruction")

    # ---- questions: the lead asks one thing at a time, and only the researcher answers ----------------

    @staticmethod
    def open_question(s: State) -> dict[str, Any] | None:
        return next((q for q in s.questions if q["answer"] is None), None)

    @_command
    def ask(self, actor: str, text: str, options: list[str], why: str = "", recommend: int = 0) -> str:
        """One question for the researcher, with the answers to choose from. A second one waits for the answer."""
        s = self.state()
        self._agent_may_act(s)
        if actor != "research-lead":
            raise KernelError(
                "only the research lead asks the researcher. Tell the research lead what you need to know."
            )
        waiting = self.open_question(s)
        if waiting is not None:
            raise KernelError(
                f"One question at a time. {waiting['id']} is still open: end your message and wait for the answer."
            )
        text, why = " ".join(text.split()), " ".join(why.split())
        options = [" ".join(option.split()) for option in options]
        if not 1 <= len(text) <= 400:
            raise KernelError("a question has 1 to 400 characters. Ask one thing.")
        if not 2 <= len(options) <= 6:
            raise KernelError(
                "a question has 2 to 6 answers to choose from. The researcher can always write another one."
            )
        if any(not 1 <= len(option) <= 160 for option in options) or len(set(options)) != len(options):
            raise KernelError("each answer to choose from has 1 to 160 characters, and no two are the same")
        if len(why) > 300:
            raise KernelError("the reason for a question has at most 300 characters")
        if not 0 <= recommend <= len(options):
            raise KernelError(f"the recommended answer is a number from 1 to {len(options)}, or 0 for none")
        question = f"Q{len(s.questions) + 1}"
        self._emit(
            "question.ask",
            "agent",
            actor,
            {"id": question, "text": text, "options": options, "why": why, "recommended": recommend},
        )
        return question

    @_command
    def answer(self, question: str, choice: int = 0, text: str = "") -> str:
        """The researcher's answer: the number of one of the answers offered, or their own words. Given once."""
        asked = self.open_question(self.state())
        if asked is None or asked["id"] != question:
            raise KernelError(f"no question '{question}' is waiting for an answer")
        text = text.strip()
        if bool(choice) == bool(text):
            raise KernelError("choose one of the answers, or write your own answer: one of the two")
        if choice and not 1 <= choice <= len(asked["options"]):
            raise KernelError(f"the answers to choose from are numbered 1 to {len(asked['options'])}")
        if len(text) > 2000:
            raise KernelError(
                "an answer has at most 2000 characters. Tell the research lead the rest in a message."
            )
        said = asked["options"][choice - 1] if choice else text
        self._emit(
            "question.answer", "user", "researcher", {"question": question, "choice": choice, "text": said}
        )
        if text:
            from . import checklist

            checklist.capture(self, checklist.Request(text, text, [], "auto", "chat"), "chat")
        return str(said)

    @_command
    def pause(self) -> None:
        if self.state().paused:
            raise KernelError("the project is already paused")
        self._emit("project.pause", "user", "researcher", {})

    @_command
    def resume(self) -> None:
        s = self.state()
        if not (s.paused or s.closed):
            raise KernelError("the project is neither paused nor closed")
        self._emit("project.resume", "user", "researcher", {})

    @_command
    def close(self, outcome: str, reason: str) -> None:
        s = self.state()
        if s.closed:
            raise KernelError(f"the project is already closed ({s.closed})")
        if outcome not in spec.CLOSE_OUTCOMES or not reason.strip():
            raise KernelError(f"closing needs an outcome ({', '.join(spec.CLOSE_OUTCOMES)}) and a reason")
        self._emit("project.close", "user", "researcher", {"outcome": outcome, "reason": reason})

    @_command
    def record_denial(self, tool: str, reason: str) -> None:
        self._emit("guard.deny", "kernel", "guard", {"tool": tool, "reason": reason})

    # ---- helpers ---------------------------------------------------------------

    @staticmethod
    def _stage_rule(s: State, stage: int) -> dict[str, Any]:
        if isinstance(stage, bool) or not isinstance(stage, int) or not 0 <= stage < len(s.stages):
            raise KernelError(f"stages run from 0 to {len(s.stages) - 1}")
        return s.stages[stage]

    @staticmethod
    def _open_finding(s: State, finding: str) -> dict[str, Any]:
        f = s.findings.get(finding)
        if f is None or f["status"] != "open":
            raise KernelError(f"no open finding '{finding}'")
        return f
