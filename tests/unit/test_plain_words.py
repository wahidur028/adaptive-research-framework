"""Every text that asks the researcher to accept, to refuse or to start something is in simple, controlled English.

Owner's instruction of 2 December 2026: "the instructions will be well written and easy english, follow
ASD-STE100". ASD-STE100 Simplified Technical English has writing rules and a dictionary of approved words.
These tests hold the texts to the writing rules that a program can check: at most 20 words in a sentence,
no contractions, no passive forms, no "-ing" verb forms outside a short list, at most six sentences in a
block, and one word for one thing. They do not check the words against the standard's dictionary.
"""

import re
from pathlib import Path
from typing import Any

import pytest
from test_kernel import BRIEF, _through

from arf_kernel import choices, web
from arf_kernel.kernel import Kernel

LIMIT = 20
CONTRACTION = re.compile(r"\b\w+(n't|'re|'ll|'ve|'d)\b|\b(it|that|there|what|let)'s\b", re.I)
PASSIVE = re.compile(
    r"\b(is|are|was|were|be|been|being|gets?|got)\s+(not\s+)?(\w+ed|written|told|kept|done|set|run|shown|taken|made|"
    r"given|sent|held|read|seen|known|lost|found)\b",
    re.I,
)
# Words in "-ing" that are not a verb form here, and the one headline that the owner named as right.
ING_ALLOWED = {"nothing", "anything", "something", "everything", "during", "thing", "asking", "working"}
STATES = ("paused", "stopped", "finished", "used", "fixed")  # adjectives after "is", not passive verbs
ONE_WORD = {  # the word on the left is not used; the word on the right is the one word for that thing
    "job": "run",
    "brief": "plan",
    "stage": "step",
    "gate": "check",
    "finding": "problem",
    "terminal": "page",
    "execute": "run",
    "utilize": "use",
    "proceed": "continue",
}


def sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def faults(text: str) -> list[str]:
    """The writing rules that this text breaks. An empty list means: none of the checked rules."""
    out = []
    parts = sentences(text)
    if len(parts) > 6:
        out.append(f"more than six sentences in one block: {text!r}")
    for sentence in parts:
        words = re.findall(r"[A-Za-z0-9'%-]+", sentence)
        if len(words) > LIMIT:
            out.append(f"{len(words)} words in one sentence: {sentence!r}")
        if CONTRACTION.search(sentence):
            out.append(f"a contraction: {sentence!r}")
        found = PASSIVE.search(sentence)
        if found and found.group(3).lower() not in STATES:
            out.append(f"a passive form '{found.group(0)}': {sentence!r}")
        for word in words:
            low = word.lower()
            if low.endswith("ing") and low not in ING_ALLOWED and not word[0].isupper():
                out.append(f"an -ing form '{word}': {sentence!r}")
            if low in ONE_WORD:
                out.append(f"'{word}' where the page says '{ONE_WORD[low]}': {sentence!r}")
        if ";" in sentence:
            out.append(f"a semicolon: {sentence!r}")
    return out


def _every_decision_text(tmp_path: Path) -> dict[str, str]:
    """Each text of this kind, for a study that holds one of everything a person can decide."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    fresh = Kernel.create(tmp_path / "a", "demo")
    fresh.brief_propose("research-lead", BRIEF)
    k = _through(tmp_path / "b", 3)
    k.runs_set("ask")
    job = k.job_reserve("experiment-team", 4, "python train.py", expect="loss below 1.92", experiment="E01")
    change = k.change_request("research-lead", "brief", "add a noisy case")
    k.change_impact("research-lead", change, "two more runs")
    finding = k.finding_open("red-team", 3, "major", "the baseline is weak")
    s = k.state()
    cases: list[tuple[str, Any, dict[str, Any]]] = [
        ("confirm", fresh.state(), {}),
        ("budget", s, {"limit": 5, "unit": "experiments"}),
        ("allow", s, {"job": job}),
        ("allow", s, {"job": "all"}),
        ("decide", s, {"change": change, "decision": "accept"}),
        ("decide", s, {"change": change, "decision": "drop"}),
        ("overrule", s, {"finding": finding, "reason": "checked by hand"}),
        ("instruct", s, {"text": "use 500 trials"}),
        ("pause", s, {}),
        ("resume", s, {}),
        ("close", s, {"outcome": "BLOCKED", "reason": "no data"}),
        ("runs", s, {"mode": "auto"}),
        ("runs", s, {"mode": "ask"}),
    ]
    texts: dict[str, str] = {}
    for action, state, fields in cases:
        told = choices.explain(action, state, fields)
        assert told["title"] and told["lines"] and told["yes"] and told["no"] and told["after"], action
        tag = action + ":" + ",".join(str(v) for v in fields.values())
        for number, line in enumerate(told["lines"]):
            texts[f"{tag} line {number}"] = line
        texts[f"{tag} after"] = told["after"]
        texts[f"{tag} title"] = told["title"]
        texts[f"{tag} yes"], texts[f"{tag} no"] = told["yes"], told["no"]
    for action, text in choices.WHY.items():
        texts[f"why {action}"] = text
    texts["disagree"], texts["working"], texts["stopped"] = choices.DISAGREE, choices.WORKING, choices.STOPPED
    return texts


def test_every_decision_text_keeps_the_writing_rules(tmp_path: Path) -> None:
    texts = _every_decision_text(tmp_path)
    assert len(texts) > 60
    broken = [f"{where}: {fault}" for where, text in texts.items() for fault in faults(text)]
    assert not broken, "\n".join(broken)


def test_the_checker_itself_finds_each_kind_of_fault() -> None:
    assert faults("Set the budget. The team continues.") == []
    assert any("words in one sentence" in f for f in faults("word " * 21 + "end."))
    assert any("contraction" in f for f in faults("You don't have to do anything."))
    assert any("passive" in f for f in faults("The research lead was told."))
    assert any("passive" in f for f in faults("This is what will be written into the record."))
    assert any("-ing form" in f for f in faults("The team is running a program."))
    assert any("'job'" in f for f in faults("Allow the job."))
    assert any("six sentences" in f for f in faults("A. B. C. D. E. F. G."))
    assert any("semicolon" in f for f in faults("Read it; then decide."))
    assert faults("The work is paused.") == [], "a state after 'is' is not a passive verb"


def test_the_old_unclear_sentences_are_gone_from_the_page() -> None:
    page = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    server = Path(web.__file__).read_text(encoding="utf-8")
    for old in (
        "Please read this first",
        "This is what will be written into the record of your study",
        "Yes, I decide this",
        "No, go back",
        "The research lead was told",
        "Nothing is running from this page right now",
        "The team has stopped and waits for you. It goes on when you say so.",
        "Please answer every question",
    ):
        assert old not in page and old not in server, old


def test_each_decision_says_what_happens_with_the_values_the_person_gave(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    told = choices.explain("budget", k.state(), {"limit": 5, "unit": "experiments"})
    assert told["title"] == "Set the budget" and told["yes"] == "Set the budget to 5 experiments"
    assert told["lines"][0] == "You set the budget to 5 experiments."
    assert told["after"] == "The budget is 5 experiments. The research lead continues the work now."
    k.runs_set("ask")
    job = k.job_reserve("experiment-team", 4, "python train.py", expect="x")
    allow = choices.explain("allow", k.state(), {"job": job})
    assert allow["yes"] == f"Allow run {job}" and allow["no"] == "Do not allow now"
    assert any("nothing starts" in line for line in allow["lines"])
    assert choices.explain("no-such-action", k.state(), {})["title"] == ""


@pytest.mark.parametrize("action", ["confirm", "budget", "allow", "decide", "resume"])
def test_a_decision_that_waits_says_why_the_team_needs_it(action: str) -> None:
    assert len(sentences(choices.WHY[action])) in (2, 3)
