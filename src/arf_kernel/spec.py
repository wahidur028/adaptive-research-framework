"""The stage machine and the authority table, as data.

Stages and their exit evidence follow section 4 of the owner's framework package.
The review roles before any code (stages 2 and 3) are required in this version:
the owner asked for the red team, the devil's advocate and the design team to
check an idea before code is written.
"""

from __future__ import annotations

from typing import Any

# 0.2 added the review study type. 0.3 adds four more study types, execution modes, the checked
# Exposure Score, the honest stop and job cancellation. 0.4 adds the checked formats for claims,
# experiments and the claim audit, the audit at the end of an experiment, and runs that the researcher
# allows. A record replays under the rules it was made with: see ``at_least``.
RULES_VERSION = "arf-rules-0.4"


def at_least(rules: str, version: str) -> bool:
    """True if a record made under ``rules`` follows the rules of ``version`` (for example "0.4") or later."""

    def number(text: str) -> tuple[int, ...]:
        return tuple(int(part) for part in text.rsplit("-", 1)[-1].split(".") if part.isdigit())

    return number(rules) >= number(version)


# The states of a claim while the study runs, and the states it may have at the final audit.
CLAIM_STATUSES = ("hypothesis", "supported", "refuted")
AUDIT_STATUSES = ("supported", "refuted", "inconclusive", "exploratory", "untested")

# A role listed under "accept" must return the verdict "accept" on the current stage package.
# A role listed under "report" must have reported on it; its objections become findings.
EXPERIMENT_STAGES: list[dict[str, Any]] = [
    {"id": 0, "name": "Interview and brief", "artifacts": [], "accept": [], "report": []},
    {
        "id": 1,
        "name": "Problem and literature",
        "artifacts": ["problem-evidence", "gap-claim"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    {
        "id": 2,
        "name": "Adversarial idea development",
        "artifacts": ["claims", "exposure-score"],
        "accept": ["adjudicator"],
        "report": ["red-team", "devils-advocate"],
    },
    {
        "id": 3,
        "name": "Protocol and technical design",
        "artifacts": [
            "protocol",
            "technical-spec",
            "architecture",
            "workflow",
            "implementation-plan",
            "validation-plan",
        ],
        "accept": ["design-reviewer"],
        "report": [],
        "needs_budget": True,
    },
    {
        "id": 4,
        "name": "Pilot and implementation",
        "artifacts": ["code", "baseline-check"],
        "accept": ["code-validation"],
        "report": [],
    },
    {
        "id": 5,
        "name": "Investigation and iteration",
        "artifacts": ["results"],
        "accept": ["adjudicator"],
        "report": ["red-team"],
    },
    {
        "id": 6,
        "name": "Freeze and confirmation",
        "artifacts": ["analysis-freeze", "confirmation-result"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    {
        "id": 7,
        "name": "Synthesis and venue assessment",
        "artifacts": ["manuscript", "report"],
        "accept": ["contribution-panel"],
        "report": [],
    },
]

# A literature review or synthesis: no code, no compute budget and no confirmation run.
# The idea is still attacked in stage 2 and the protocol is still reviewed in stage 3.
# In place of code and a held-out run, the evidence is tabulated and every claim is audited against it.
REVIEW_STAGES: list[dict[str, Any]] = [
    EXPERIMENT_STAGES[0],
    EXPERIMENT_STAGES[1],
    EXPERIMENT_STAGES[2],
    {
        "id": 3,
        "name": "Review protocol",
        "artifacts": ["protocol"],
        "accept": ["design-reviewer"],
        "report": [],
    },
    {
        "id": 4,
        "name": "Evidence collection and appraisal",
        "artifacts": ["evidence-table"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    {
        "id": 5,
        "name": "Synthesis",
        "artifacts": ["results"],
        "accept": ["adjudicator"],
        "report": ["red-team"],
    },
    {
        "id": 6,
        "name": "Claim audit",
        "artifacts": ["claim-audit"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    EXPERIMENT_STAGES[7],
]

# A study that cannot be run with the resources at hand. It ends in a reviewed design, not in results.
# Every claim in a blueprint is untested, and its report says so.
BLUEPRINT_STAGES: list[dict[str, Any]] = [
    EXPERIMENT_STAGES[0],
    EXPERIMENT_STAGES[1],
    EXPERIMENT_STAGES[2],
    {**EXPERIMENT_STAGES[3], "needs_budget": False},
    {
        "id": 4,
        "name": "Blueprint and handoff",
        "artifacts": ["blueprint", "report"],
        "accept": ["contribution-panel"],
        "report": [],
    },
]

_CLAIM_AUDIT = {"artifacts": ["claim-audit"], "accept": ["evidence-verifier"], "report": []}
_CHALLENGED_RESULT = {"artifacts": ["results"], "accept": ["adjudicator"], "report": ["red-team"]}
_PLAN = {"id": 3, "artifacts": ["protocol"], "accept": ["design-reviewer"], "report": []}

# Theory and mathematics: the evidence is a proof. Numerical examples are not proofs.
THEORY_STAGES: list[dict[str, Any]] = [
    *EXPERIMENT_STAGES[:3],
    {**_PLAN, "name": "Proof plan"},
    {
        "id": 4,
        "name": "Derivation and proof",
        "artifacts": ["proof"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    {"id": 5, "name": "Counterexample search and challenge", **_CHALLENGED_RESULT},
    {"id": 6, "name": "Proof audit", **_CLAIM_AUDIT},
    EXPERIMENT_STAGES[7],
]

# Qualitative, historical and interpretive work: the evidence is a traceable record of sources or data.
QUALITATIVE_STAGES: list[dict[str, Any]] = [
    *EXPERIMENT_STAGES[:3],
    {**_PLAN, "name": "Study protocol"},
    {
        "id": 4,
        "name": "Collection and source record",
        "artifacts": ["source-record"],
        "accept": ["evidence-verifier"],
        "report": [],
    },
    {"id": 5, "name": "Interpretation and challenge", **_CHALLENGED_RESULT},
    {"id": 6, "name": "Credibility audit", **_CLAIM_AUDIT},
    EXPERIMENT_STAGES[7],
]

# An exploratory study runs code and looks for patterns, but it has no confirmation run.
# In place of the freeze, every claim is audited: it is labelled exploratory and names how it could be confirmed.
EXPLORATORY_STAGES: list[dict[str, Any]] = [
    *EXPERIMENT_STAGES[:6],
    {"id": 6, "name": "Claim audit", **_CLAIM_AUDIT},
    EXPERIMENT_STAGES[7],
]

PROFILES: dict[str, list[dict[str, Any]]] = {
    "experiment": EXPERIMENT_STAGES,
    "exploratory": EXPLORATORY_STAGES,
    "review": REVIEW_STAGES,
    "theory": THEORY_STAGES,
    "qualitative": QUALITATIVE_STAGES,
    "blueprint": BLUEPRINT_STAGES,
}
STAGES = EXPERIMENT_STAGES  # the default when a brief names no study type
STUDY_FIELD = "study_type"

# The nine research designs of the owner's package (references/methodology.md) and the study type for each.
# A test keeps this complete, so that no kind of project is left without a way through the framework.
DESIGN_BRANCHES: dict[str, str] = {
    "controlled empirical study": "experiment",
    "observational or causal analysis": "experiment",
    "predictive or computational method": "experiment",
    "engineering or simulation": "experiment",
    "theory or mathematics": "theory",
    "qualitative inquiry": "qualitative",
    "systematic review or meta-analysis": "review",
    "historical or interpretive study": "qualitative",
    "exploratory study": "exploratory",
}

# The four execution modes of the owner's package (section 8) and the study types each one fits.
# The first mode listed for a study type is its default.
MODE_FIELD = "execution_mode"
EXECUTION_MODES: dict[str, tuple[str, ...]] = {
    "experiment": ("FULL_EXECUTION", "LIMITED_EXECUTION"),
    "exploratory": ("FULL_EXECUTION", "LIMITED_EXECUTION"),
    "review": ("NONEMPIRICAL_EXECUTION",),
    "theory": ("NONEMPIRICAL_EXECUTION",),
    "qualitative": ("NONEMPIRICAL_EXECUTION",),
    "blueprint": ("BLUEPRINT_ONLY",),
}


def mode_of(brief: dict[str, str]) -> str:
    return brief.get(MODE_FIELD) or EXECUTION_MODES[brief.get(STUDY_FIELD, "experiment")][0]


def stages_for(brief: dict[str, str], rules: str = RULES_VERSION) -> list[dict[str, Any]]:
    """The stage rules that a brief selects. The researcher confirms the study type and mode with the brief."""
    stages = PROFILES[brief.get(STUDY_FIELD, "experiment")]
    if at_least(rules, "0.4"):
        # Since 0.4 a study with a confirmation run also ends its stage 6 with an audit of every claim.
        stages = [
            {**st, "artifacts": [*st["artifacts"], "claim-audit"]}
            if "confirmation-result" in st["artifacts"]
            else st
            for st in stages
        ]
    if mode_of(brief) == "LIMITED_EXECUTION":
        # A reduced-scale study bounds its claims and hands over the full follow-on blueprint.
        last = stages[-1]
        return [*stages[:-1], {**last, "artifacts": [*last["artifacts"], "blueprint"]}]
    return stages


# The nine fixed dimensions of the Exposure Score (owner's package, references/exposure-score.md).
EXPOSURE_DIMENSIONS: dict[str, str] = {
    "D1": "Problem importance: is the need demonstrated, consequential and properly scoped?",
    "D2": "Novelty: does the closest verified prior work leave room for the claimed contribution?",
    "D3": "Logical and mathematical soundness: do definitions, assumptions, derivations and conclusions agree?",
    "D4": "Scientific assumptions and mechanism: is the explanation supported and distinguishable from rivals?",
    "D5": "Testability and identification: can the planned evidence tell the claims apart?",
    "D6": "Comparisons and analysis: are baselines, controls, matching, uncertainty and analysis defensible?",
    "D7": "Feasibility: are the data, tools, expertise, hardware, permissions and budget there or credibly planned?",
    "D8": "Reproducibility and integrity: can provenance, procedures and reported findings be traced and checked?",
    "D9": "Contribution and venue fit: does the contribution meet the audience's criteria without overstating?",
}

DESIGN_STAGE = 3  # no code file may be written before this stage's gate has passed

ROLES = sorted({r for stages in PROFILES.values() for s in stages for r in s["accept"] + s["report"]})

PANEL_REVIEWERS = ("novelty-reviewer", "methods-reviewer", "contribution-panel")
PANEL_CHAIRS = {"conference": "area-chair", "journal": "handling-editor"}

# Who may issue each command. "user" means the researcher's own terminal, never the agent.
AUTHORITY: dict[str, str] = {
    "project.init": "any",  # creating an empty project decides nothing
    "brief.propose": "agent",
    "brief.confirm": "user",
    "artifact.register": "agent",
    "panel.mode": "user",
    "panel.open": "agent",
    "panel.review": "agent",
    "panel.respond": "agent",
    "panel.recheck": "agent",
    "panel.decide": "agent",
    "review.request": "agent",
    "review.submit": "agent",
    "finding.open": "agent",
    "finding.resolve": "agent",
    "finding.overrule": "user",
    "gate.pass": "agent",
    "budget.set": "user",
    "job.reserve": "agent",
    "job.dispatch": "agent",
    "job.settle": "agent",
    "job.cancel": "agent",
    "job.result": "agent",
    "job.allow": "user",
    "runs.mode": "user",
    "skill.use": "agent",
    "library.move": "kernel",
    "change.request": "agent",
    "change.impact": "agent",
    "change.decide": "user",
    "instruction.add": "user",
    "question.ask": "agent",  # the research lead asks the researcher one thing
    "question.answer": "user",  # only the researcher answers: the lead cannot fill in the interview itself
    "project.pause": "user",
    "project.resume": "user",
    "project.close": "user",
    "guard.deny": "kernel",
}

BLOCKING_SEVERITIES = ("critical", "major")
SEVERITIES = ("critical", "major", "minor")
CHANGE_CLASSES = ("ask", "steer", "brief", "budget", "pause", "overrule")

# File types the guard treats as code before the design gate.
CODE_SUFFIXES = (".py", ".ipynb", ".m", ".r", ".jl", ".c", ".cc", ".cpp", ".h", ".hpp", ".rs", ".go", ".java",
                 ".js", ".ts", ".sh", ".f90")  # fmt: skip

# Commands that only the researcher runs, in their own terminal. The guard refuses them to the agent.
USER_COMMANDS = (
    "panel-mode",
    "confirm",
    "budget",
    "decide",
    "overrule",
    "instruct",
    "pause",
    "resume",
    "close",
    "allow",
    "runs",
    "answer",
)
# Programs of the researcher that the guard refuses to the agent, besides the commands above.
RESEARCHER_PROGRAMS = ("app", "codex", "skills-update", "skills-auto", "skills-manual", "skills-library")
# Ways a project can end before its last gate. A rigorous negative or inconclusive ending is a valid ending.
CLOSE_OUTCOMES = ("STOPPED_INCONCLUSIVE", "STOPPED_GATE_FAILED", "BUDGET_EXHAUSTED", "BLOCKED")
# Commands that change nothing, allowed to the agent while the project is paused.
READ_COMMANDS = (
    "status",
    "report",
    "verify",
    "brief-show",
    "change-request",
    "change-impact",
    "task-list",
    "task-show",
    "todo-list",
    "todo-show",
    "panel-show",
)

# What this version can honestly say about its protection on Claude Code before any host test.
ASSURANCE: dict[str, str] = {
    "identity": "declared: an agent names itself, and nothing attests it",
    "review": "declared: reviewer and producer are compared by declared name",
    "custody": "none attested: the agent runs as the same user and could write the record file",
    "interception": "partial: only tool calls that reach the hook are checked",
    "researcher": "declared: a decision needs a typed code at a terminal or a browser session opened from the "
    "terminal; neither proves that a human decided",
}
