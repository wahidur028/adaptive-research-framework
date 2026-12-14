"""The researcher's menu: type ``arf``, read plain words, choose a number.

Every decision goes through the same path as the typed commands (``cli._researcher``): the kernel
checks it, the decision is shown, a code is typed, and only then is it recorded.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import choices, home
from .cli import _researcher, report, status
from .kernel import Kernel, KernelError

Action = Callable[[], str | None]

PAGE = "Open the page in my browser"
HOW_TO_START = "In Claude Code, type  /arf:research  and then your question."


class _Leave(Exception):  # noqa: N818  (a signal, not an error)
    pass


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        raise _Leave from None


def _pick(items: list[str], zero: str = "Leave") -> int:
    """Show numbered choices and return the chosen index, or -1 for 0."""
    for n, label in enumerate(items, 1):
        print(f"  {n}  {label}")
    print(f"  0  {zero}")
    while True:
        typed = _ask("Number: ")
        if typed.isdigit() and int(typed) <= len(items):
            return int(typed) - 1
        print("Please type one of the numbers shown.")


def _open_claude(folder: Path) -> str | None:
    print(f"\nYour study folder is: {folder}\n{HOW_TO_START}\n")
    if shutil.which("claude") is None:
        return "Claude Code was not found on this computer. Install it, open it in that folder, then do the step above."
    sys.stdout.flush()
    os.chdir(folder)
    os.execvp("claude", ["claude"])  # noqa: S606, S607 - the researcher's own Claude Code, in the study folder


def _open_page() -> str | None:
    from . import web  # imported here: the page builds on the command line module

    web.serve()
    return None


def _start_new() -> str | None:
    name = _ask("Give your study a short name: ")
    if not name:
        return "No name was given. Nothing was created."
    return _open_claude(home.new_folder(name))


def _number(prompt: str) -> int:
    while True:
        typed = _ask(prompt)
        if typed.isdigit():
            return int(typed)
        print("Please type a whole number, for example 25.")


def _decide(kernel: Kernel, choice: dict[str, Any]) -> str | None:
    """Ask the questions of one choice, then take the decision through the terminal's check."""
    answers = dict(choice["preset"])
    for field in choice["fields"]:
        if field["kind"] == "number":
            answers[field["name"]] = _number(field["ask"])
        elif field["kind"] == "answer":  # one of the lead's answers, or the researcher's own words
            print(field["ask"])
            labels = [label for _, label in field["options"]]
            picked = _pick([*labels, field["own"]], zero=field["zero"])
            if picked < 0:
                return None
            own = picked == len(labels)
            answers["choice"] = 0 if own else field["options"][picked][0]
            answers["text"] = _ask("Your answer: ") if own else ""
        elif field["kind"] == "pick":
            print(field["ask"])
            picked = _pick([label for _, label in field["options"]], zero=field["zero"])
            if picked < 0:
                return None
            answers[field["name"]] = field["options"][picked][0]
        else:
            answers[field["name"]] = _ask(field["ask"])
    return _researcher(kernel, argparse.Namespace(cmd=choice["action"], **answers))


def _bound(kernel: Kernel, choice: dict[str, Any]) -> Action:
    return lambda: _decide(kernel, choice)


def _choices(kernel: Kernel) -> tuple[list[tuple[str, Action]], list[tuple[str, Action]]]:
    """What waits for the researcher, and what else they can do."""
    waiting: list[tuple[str, Action]] = []
    other: list[tuple[str, Action]] = []
    for choice in choices.available(kernel, kernel.state()):
        (waiting if choice["waiting"] else other).append((choice["label"], _bound(kernel, choice)))
    other.append(("See the full report", lambda: report(kernel, kernel.state())))
    other.append(("Open this study in Claude Code", lambda: _open_claude(kernel.root)))
    other.append(("Start a new study", _start_new))
    other.append((PAGE, _open_page))
    return waiting, other


def _show(kernel: Kernel) -> list[Action]:
    s = kernel.state()
    st = status(kernel, s)
    total = len(s.stages)
    print(f"\nYour study: {s.project}")
    if s.stage >= total:
        print(f"All {total} steps are done.")
    else:
        name = s.stages[s.stage]["name"]
        print(f"Step {s.stage + 1} of {total}: {name}\n  {choices.STEP_PLAIN.get(name, '')}")
    print(f"Right now: {choices.plain_status(s, st['workflow'])}")
    waiting, other = _choices(kernel)
    actions, n = [], 0
    for title, group in (("Waiting for you:", waiting), ("You can also:", other)):
        if group:
            print(f"\n{title}")
        for label, action in group:
            n += 1
            print(f"  {n}  {label}")
            actions.append(action)
    print("  0  Leave")
    return actions


def _study() -> Kernel | None:
    """The study of this folder, or one the researcher picks from those used on this computer."""
    here = Kernel.find_root(Path.cwd())
    if here is not None:
        home.remember(here)
        return Kernel.open(here)
    found = []
    for root in home.known():
        try:
            found.append((Kernel.open(root).state().project, root))
        except KernelError:
            found.append((f"{root.name} (its record is damaged)", root))
    print("Which study?" if found else f"There is no study yet on this computer.\n{HOW_TO_START}\n")
    choice = _pick([*(name for name, _ in found), "Start a new study", PAGE])
    if choice < 0:
        return None
    if choice >= len(found):
        print((_open_page() if choice > len(found) else _start_new()) or "")
        return None
    return Kernel.open(found[choice][1])


def run() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(
            "arf: this is the researcher's menu. Open your own terminal, type  arf  and press Enter. "
            "Agents use: arf status",
            file=sys.stderr,
        )
        return 1
    try:
        kernel = _study()
        while kernel is not None:
            try:
                actions = _show(kernel)
            except KernelError as exc:
                print(f"arf: {exc}", file=sys.stderr)
                return 1
            while True:
                typed = _ask("Number: ")
                if typed.isdigit() and int(typed) <= len(actions):
                    break
                print("Please type one of the numbers shown.")
            if typed == "0":
                break
            try:
                done = actions[int(typed) - 1]()
            except KernelError as exc:
                done = f"That did not work: {exc}"
            if done:
                print(f"\n{done}")
    except _Leave:
        print()
    return 0
