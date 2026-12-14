"""What the researcher can decide now, in plain words. One list for the terminal menu and the web page."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from . import budget, spec
from .kernel import Kernel, State

PLAIN = {
    "INTERVIEWING": "The research lead waits for your question or your answers.",
    "AWAITING_SCOPE_CONFIRMATION": "The plan is written. It waits for your yes.",
    "WORKING": "The team is working.",
    "WAITING_FOR_OWNER": "The team waits for you.",
    "READY_FOR_VALIDATION": "The analysis is fixed. The final check comes next.",
    "PAUSED": "You paused the work.",
    "COMPLETED": "The study is finished.",
    "BLUEPRINT_COMPLETE": "The plan is finished. Nothing in it was tested.",
}
OUTCOMES = {
    "STOPPED_INCONCLUSIVE": "The study could not answer the question",
    "STOPPED_GATE_FAILED": "The work did not pass a check, and it cannot be repaired",
    "BUDGET_EXHAUSTED": "The budget is used up",
    "BLOCKED": "Something outside the study stops it",
}


# One plain line for each step of each study type. A test fails if a step has no line.
STEP_PLAIN = {
    "Interview and brief": "You and the research lead agree on the plan.",
    "Problem and literature": "The team checks that the problem is real and reads what others have done.",
    "Adversarial idea development": "A second team attacks the idea to find its weak points.",
    "Protocol and technical design": "The team writes how the work will be done. A reviewer checks it before any code is written.",
    "Pilot and implementation": "The team builds the code in small parts. A tester checks each part.",
    "Investigation and iteration": "The team runs the study and looks hard at the results.",
    "Freeze and confirmation": "The method is fixed. Then comes one final test on fresh data.",
    "Synthesis and venue assessment": "The team writes the paper and the report. A panel judges them.",
    "Review protocol": "The team fixes how it will search and judge sources, before it reads for answers.",
    "Evidence collection and appraisal": "The team reads the sources and notes what each one really shows.",
    "Synthesis": "The team draws the conclusions that the sources support.",
    "Claim audit": "Every claim is tied to its evidence. A claim without support is removed or marked.",
    "Proof plan": "The team writes down what must be proved, and from which assumptions.",
    "Derivation and proof": "The team writes the proofs step by step.",
    "Counterexample search and challenge": "A second team tries to break each statement.",
    "Proof audit": "Every statement is tied to its proof. A guess is marked as a guess.",
    "Study protocol": "The team writes how material is collected and read, and how people are protected.",
    "Collection and source record": "The team collects the material and records where each piece came from.",
    "Interpretation and challenge": "The team says what the material means. A second team looks for other readings.",
    "Credibility audit": "Every claim is tied to its sources.",
    "Blueprint and handoff": "The team writes the full plan for someone who has the means to do it. Nothing in it is tested.",
}


def plain_blocker(line: str) -> str:
    """One thing that a step still needs, in words for a person who does not know the kernel's terms."""
    rules: list[tuple[str, Callable[[re.Match[str]], str]]] = [
        (r"the researcher has not confirmed", lambda m: "You have not said yes to the plan yet."),
        (r"the researcher has not set a budget", lambda m: "You have not set a budget yet."),
        (
            r"the gate of stage (\d+) is not current",
            lambda m: f"Step {int(m.group(1)) + 1} must be checked again.",
        ),
        (r"artifact missing: (.+)", lambda m: f"The team has not delivered yet: {m.group(1)}."),
        (
            r"the claims changed after '(.+?)' was",
            lambda m: f"The claims changed. The team must check this again: {m.group(1)}.",
        ),
        (r"no 'accept' from (\S+)", lambda m: f"The reviewer has not accepted the work yet: {m.group(1)}."),
        (r"no report from (\S+)", lambda m: f"The reviewer has not reported yet: {m.group(1)}."),
        (r"open \w+ finding (\w+):", lambda m: f"A problem the reviewers found is still open: {m.group(1)}."),
    ]
    for pattern, plain in rules:
        found = re.match(pattern, line)
        if found:
            return plain(found)
    return line


def plain_status(s: State, workflow: str) -> str:
    return PLAIN.get(workflow) or f"You stopped the study. {OUTCOMES[s.closed]}: {s.closed_reason}"


def _text(name: str, ask: str) -> dict[str, Any]:
    return {"name": name, "kind": "text", "ask": ask}


def available(kernel: Kernel, s: State) -> list[dict[str, Any]]:
    """Each choice: the action, a label, whether it waits for the researcher, values already known, questions to ask."""
    out: list[dict[str, Any]] = []

    def add(action: str, label: str, waiting: bool = False, preset: dict[str, Any] | None = None, fields: list[dict[str, Any]] | None = None) -> None:  # fmt: skip
        out.append({"action": action, "label": label, "waiting": waiting, "preset": preset or {}, "fields": fields or [],
                    "why": WHY.get(action, "")})  # fmt: skip

    if s.closed:
        add("resume", "Open the study again")
        return out
    asked = Kernel.open_question(s)
    if asked is not None:
        pick = {"name": "choice", "kind": "answer", "ask": asked["text"], "zero": "Answer later",
                "own": "None of these: I write my own answer",
                "options": [[number, option] for number, option in enumerate(asked["options"], start=1)]}  # fmt: skip
        add(
            "answer",
            f"Answer the research lead's question: {asked['text'][:70]}",
            waiting=True,
            preset={"question": asked["id"]},
            fields=[pick],
        )
    if s.brief_version and not s.brief_confirmed:
        add("confirm", f"Say yes to the plan (version {s.brief_version})", waiting=True)
    for key, c in s.changes.items():
        if c["status"] == "open" and c["impact"]:
            pick = {"name": "decision", "kind": "pick", "ask": "What do you decide?", "zero": "Decide later",
                    "options": [["accept", "Yes, do it"], ["drop", "No, drop it"]]}  # fmt: skip
            add(
                "decide",
                f"Decide on change {key}: {c['text'][:70]}",
                waiting=True,
                preset={"change": key},
                fields=[pick],
            )
    if any(stage.get("needs_budget") for stage in s.stages):  # a study that runs nothing has no budget
        needs = s.invalid_budget or (
            s.stage < len(s.stages) and s.stages[s.stage].get("needs_budget") and s.budget_limit <= 0
        )
        units = budget.options(s.budget_unit, s.committed)
        ask: list[dict[str, Any]] = [
            {
                "name": "limit",
                "kind": "number",
                "label": "Total limit",
                "ask": "How much can the team use? Write a whole number, for example 25: ",
                "value": s.budget_limit if s.budget_limit and not s.invalid_budget else "",
            },
            {
                "name": "unit",
                "kind": "select",
                "label": "Unit",
                "ask": "What do you count? For example experiments or hours: ",
                "options": list(units.items()),
                "value": s.budget_unit.strip() if not s.invalid_budget else "",
            },
        ]
        add(
            "budget",
            "Fix the budget"
            if s.invalid_budget
            else "Set the budget"
            if s.budget_limit <= 0
            else "Change the budget",
            waiting=bool(needs),
            fields=ask,
        )
    if spec.at_least(s.rules, "0.4"):
        for key, j in s.jobs.items():
            if (
                j["state"] == "reserved"
                and not j["allowed"]
                and s.runs_mode == "ask"
                and not s.invalid_budget
            ):
                add("allow", f"Allow run {key}: {j['command'][:60]}", waiting=True, preset={"job": key})
        if any(stage.get("needs_budget") for stage in s.stages):
            if s.runs_mode == "ask":
                add(
                    "runs",
                    "Let the team start runs without asking me, inside the budget",
                    preset={"mode": "auto"},
                )
            else:
                add("runs", "Ask me before each run", preset={"mode": "ask"})
    for key, f in s.findings.items():
        if f["status"] == "open":
            why = [_text("reason", "Why do you overrule it? Your reason is kept in the record: ")]
            add(
                "overrule",
                f"Overrule the reviewers on finding {key}: {f['text'][:60]}",
                preset={"finding": key},
                fields=why,
            )
    add(
        "instruct",
        "Tell the team something",
        fields=[_text("text", "What should the team know? Write one line: ")],
    )
    if s.paused:
        add("resume", "Start the work again", waiting=True)
    else:
        add("pause", "Pause the work")
    stop = [{"name": "outcome", "kind": "pick", "ask": "Why does the study stop?", "zero": "Do not stop",
             "options": [[key, label] for key, label in OUTCOMES.items()]}, _text("reason", "Why? Write one line: ")]  # fmt: skip
    add("close", "Stop the study for good", fields=stop)
    return out


# ---- what a decision means, for the person who takes it ----------------------------------------------------
#
# These texts ask a person to accept, to refuse or to start something. They follow the writing rules of
# ASD-STE100 Simplified Technical English: one instruction in a sentence, at most 20 words in a sentence,
# the active voice, simple tenses, and one word for one thing ("run", "budget", "plan", "step", "team").
# tests/unit/test_plain_words.py holds them to the rules that a program can check.

WHY = {
    "confirm": "The research lead wrote the plan of your study. The team starts the work only after you accept the plan.",
    "budget": "Set a total limit for all runs in this study. "
    "For example, enter 60 as the total limit and choose Elapsed minutes as the unit.",
    "allow": "The team wants to start a program on this computer. Read the command and the cost before you allow it.",
    "decide": "The research lead wrote what this change does to the study. Read it. Then accept the change or drop it.",
    "resume": "You paused the work. The team does nothing until you start the work again.",
}
DISAGREE = "If you do not agree, write to the research lead in the box below."
WORKING = "You do not have to do anything now. The next step appears here when the team needs you."
STOPPED = "The team stopped. It waits for you. Press the button to continue the work."


def explain(action: str, s: State, fields: dict[str, Any]) -> dict[str, Any]:
    """One decision in plain words: its title, what happens, the two buttons, and the sentence after it."""
    unit = s.budget_unit or "of the budget"
    title, lines, yes, no, after = "", [], "Yes", "Go back", ""
    if action == "panel-mode":
        title = "Change manuscript review"
        lines = [
            "A new review choice starts a fresh final check.",
            "Earlier steps and previous reviews stay on record.",
            "Three reviewers assess the paper, read the author reply and reassess it before a separate decision."
            if fields["mode"] != "standard"
            else "The Contribution Panel will give one verdict.",
        ]
        yes, after = (
            "Save review choice",
            "Review choice saved. Ask the research lead to continue when ready.",
        )
    elif action == "confirm":
        title = f"Accept the plan (version {s.brief_version})"
        lines = [
            "Read the plan below.",
            "If you accept the plan, the team starts the work.",
            "If something is wrong, do not accept the plan. Write to the research lead what must change.",
        ]
        yes, after = (
            "I accept the plan",
            f"You accepted the plan (version {s.brief_version}). The team starts the work now.",
        )
    elif action == "budget":
        amount = f"{fields.get('limit'):,} {fields.get('unit')}"
        title = "Set the budget"
        lines = [
            f"You set the budget to {amount}.",
            "All runs share this limit. Each run uses part of the budget.",
            "You approve each run separately."
            if s.runs_mode == "ask"
            else "The team can start approved types of work within this limit.",
        ]
        yes, after = (
            f"Set the budget to {amount}",
            f"The budget is {amount}. The research lead continues the work now.",
        )
    elif action == "allow":
        job = str(fields.get("job"))
        many = job == "all"
        title = "Allow all runs that wait" if many else f"Allow run {job}"
        lines = [
            "The team wants to start a program on this computer. The command, the cost and the expected result are below.",
            f"If you allow {'them' if many else 'it'}, the team starts the {'programs' if many else 'program'}. "
            "A run can continue for a long time.",
            f"If you do not allow {'them' if many else 'it'}, nothing starts.",
            f"The cost is in the unit of your budget: {unit}.",
        ]
        yes = "Allow all runs" if many else f"Allow run {job}"
        no = "Do not allow now"
        after = (
            "You allowed all runs that waited. The team starts them now."
            if many
            else f"You allowed run {job}. The team starts it now."
        )
    elif action == "decide":
        change, accepted = fields.get("change"), fields.get("decision") == "accept"
        title = f"Decide on change {change}"
        lines = (
            [
                "If you accept the change, the research lead applies it.",
                "A new plan or a new budget needs your decision again.",
            ]
            if accepted
            else ["If you drop the change, the study continues as before."]
        )
        yes = f"Accept change {change}" if accepted else f"Drop change {change}"
        after = (
            f"You accepted change {change}. The research lead applies it now."
            if accepted
            else f"You dropped change {change}. The study continues as before."
        )
    elif action == "overrule":
        finding = fields.get("finding")
        title = f"Overrule the reviewers on problem {finding}"
        lines = [
            "The reviewers found this problem. The step cannot continue while the problem is open.",
            "If you overrule the reviewers, the step can continue.",
            "Your reason stays in the record and in the report.",
        ]
        yes = f"Overrule problem {finding}"
        after = f"You overruled problem {finding}. Your reason is in the record. The research lead continues the work now."
    elif action == "instruct":
        title = "Tell the team something"
        lines = ["The team reads your instruction before its next piece of work."]
        yes, after = "Send the instruction", "The team has your instruction. The research lead reads it now."
    elif action == "pause":
        title = "Pause the work"
        lines = [
            "The team does no new work until you start the work again.",
            "You can start the work again at any time.",
        ]
        yes, after = (
            "Pause the work",
            'The work is paused. Press "Start the work again" when the team can continue.',
        )
    elif action == "resume":
        title = "Open the study again" if s.closed else "Start the work again"
        lines = ["The team can work again after this."]
        yes, after = title, "The work can continue. The research lead continues now."
    elif action == "close":
        title = "Stop the study for good"
        lines = [
            "The study ends now, with the reason that you give.",
            "The report keeps all the work of the team.",
            "You can open the study again later.",
        ]
        yes, after = (
            "Stop the study",
            "The study is stopped. The report has the full record. You can open the study again.",
        )
    elif action == "runs":
        auto = fields.get("mode") == "auto"
        title = "Let the team start runs without asking" if auto else "Ask me before each run"
        lines = (
            [
                "The team starts each run by itself when the cost is inside the budget.",
                "You can change this back at any time.",
            ]
            if auto
            else ["The team asks you before each run."]
        )
        yes = "Let the team start runs" if auto else "Ask me before each run"
        after = (
            "The team now starts runs by itself, inside the budget."
            if auto
            else "The team now asks you before each run."
        )
    return {"title": title, "lines": lines, "yes": yes, "no": no, "after": after}
