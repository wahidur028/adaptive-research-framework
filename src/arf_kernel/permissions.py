"""Role policy shared by the command line, Claude hook and Codex broker."""

from __future__ import annotations

from pathlib import Path

from . import spec

LEAD = "research-lead"
PRODUCERS = ("research-team", "architecture-team", "coding-team", "experiment-team", "writing-team")
REVIEWERS = frozenset(spec.ROLES) | set(spec.PANEL_REVIEWERS) | set(spec.PANEL_CHAIRS.values())
TEAMS = tuple(sorted(REVIEWERS | set(PRODUCERS)))
RUNNERS = {LEAD, "experiment-team", "coding-team"}
PRIVATE = {".arf", ".git", ".codex", ".claude"}
READ_COMMANDS = {
    "status",
    "report",
    "verify",
    "guide",
    "example",
    "writing",
    "template",
    "stats",
    "check",
    "have",
    "exposure",
    "machine",
    "literature",
}
READ_SUBCOMMANDS = {
    ("brief", "show"),
    ("job", "status"),
    ("job", "output"),
    ("panel", "show"),
    ("references", "status"),
    ("publication", "capabilities"),
    ("publication", "check"),
    ("skills", "show"),
    ("skills", "status"),
    ("skills", "catalog"),
    ("skills", "list"),
    ("skills", "find"),
    ("todo", "list"),
    ("todo", "show"),
    ("task", "show"),
    ("task", "list"),
}


def read_only(command: str, sub: str) -> bool:
    return command in READ_COMMANDS or (command, sub) in READ_SUBCOMMANDS


def command_issue(actor: str, command: str, sub: str = "") -> str:
    if command == "todo":
        if actor not in (LEAD, *TEAMS):
            return "Use a named ARF role."
        if sub in ("show", "list"):
            return ""
        if sub in ("add", "assign") and actor == LEAD:
            return ""
        if sub in ("start", "partial", "block", "submit", "read", "child"):
            return ""
        if sub in ("verify", "return", "read") and actor in ("evidence-verifier", "adjudicator"):
            return ""
        return "Only the independent evidence verifier can review submitted tasks. Only the researcher can waive or reopen them."
    if actor == LEAD:
        return ""
    if actor not in TEAMS:
        return "Choose a named ARF team."
    if command == "memory":
        if sub in (
            "propose",
            "semantic",
            "search",
            "recall",
            "history",
            "failures",
            "pending",
            "conflicts",
            "health",
        ):
            return ""
        return "Only the Research Lead or researcher can do that with study memory."
    if read_only(command, sub):
        return ""
    if command == "panel":
        if sub in ("review", "recheck") and actor in spec.PANEL_REVIEWERS:
            return ""
        if sub == "respond" and actor == "writing-team":
            return ""
        if sub == "decide" and actor in spec.PANEL_CHAIRS.values():
            return ""
    if actor in REVIEWERS:
        if command == "finding" or (command, sub) == ("review", "submit"):
            return ""
        return "Review roles can inspect study files and record their own reviews and findings only."
    if command in ("artifact", "finding") or (command == "task" and sub not in ("assign", "retry")):
        return ""
    if command == "job" and actor in RUNNERS:
        return ""
    if (command, sub) in (("references", "check"), ("publication", "export")) and actor == "writing-team":
        return ""
    if (command, sub) == ("change", "request"):
        return ""
    return f"The {actor} role cannot run this command. Ask the Research Lead."


def file_issue(root: Path, path: Path, actor: str, *, writing: bool) -> str:
    if writing and actor not in (LEAD, *PRODUCERS):
        return "Reviewers may read the study and submit reviews. They cannot edit study files."
    try:
        if path.is_file() and path.stat().st_nlink != 1:
            return "Linked files must be copied into the study before use."
        named = path.absolute().relative_to(root.absolute())
        relative = path.resolve().relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):
        return "Use a file inside the project."
    blocked = PRIVATE | ({"researcher-files"} if writing else set())
    if any(part.casefold() in blocked for part in (*named.parts, *relative.parts)):
        return "The study record, host settings and researcher uploads are protected."
    return ""


def acting_role(args: list[str], default: str) -> tuple[str, list[str]]:
    """Normalize a single explicit role anywhere on the command line."""
    words = []
    role = None
    parts = iter(args)
    for word in parts:
        if word == "--as" or word.startswith("--as="):
            if role is not None:
                raise ValueError("Only one acting role is allowed.")
            role = next(parts, "") if word == "--as" else word[5:]
            if not role or role.startswith("-"):
                raise ValueError("Give an acting role.")
        else:
            words.append(word)
    return role or default, words
