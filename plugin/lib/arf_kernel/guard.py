"""The action guard: the answer to "may this tool call run?", asked by the host's hook.

It sees only the tool calls that the host routes through the hook. A shell
command can still write a file in ways this code does not recognise, so the
guard is a guardrail, not a complete boundary. ``spec.ASSURANCE`` says so in
every report.
"""

from __future__ import annotations

import json
import os
import re
import shlex
from contextlib import closing
from pathlib import Path
from typing import Any

from . import home, literature, permissions, spec
from .kernel import RECORD_DIR, Kernel, KernelError

WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
QUIET_TOOLS = ("Read", "Grep", "Glob", "LS", "TodoWrite")

ALLOW = ("allow", "")


REDIRECT_TARGET = re.compile(r"""(?:>>?|\btee\b(?:\s+-a)?)\s*["']?([^\s"';|&<>]+)""")
NO_CODE = (
    "No code before the design gate. Stages 0 to 3 must be passed and current first: the idea is "
    "reviewed in stage 2 and the technical design in stage 3. Run 'arf status' to see what is missing."
)


# Programs that give a command a pretend terminal. An agent could use one to answer the researcher's prompts.
PTY_TOOLS = ("script", "expect", "unbuffer", "socat", "tmux", "screen", "pexpect")
PTY_WORDS = re.compile(r"\b(pty|openpty|forkpty|pexpect|ptyprocess)\b")


def _words(command: str) -> list[str]:
    try:
        return shlex.split(command, comments=True, posix=True)
    except ValueError:
        return command.split()


PAGE = "Do not talk to the researcher's web page. It takes the researcher's decisions. Use the arf commands."


def _names_the_page(text: str) -> bool:
    """True if the text names the address of ARF's web page while that page runs."""
    if "arf-open:" in text.casefold():
        return True
    port = home.app_port()
    return port is not None and bool(
        re.search(rf"(127\.0\.0\.1|localhost|\[::1\]|0\.0\.0\.0):{port}\b", text)
    )


def _is_code(name: str) -> bool:
    return Path(name).suffix.lower() in spec.CODE_SUFFIXES


def shell_writes_code(command: str) -> bool:
    """True if the command line would create or change a file with a code suffix.

    It reads redirections, tee, and the usual file commands. It cannot read every program:
    this is a check on honest mistakes, not a wall (see ASSURANCE in spec.py).
    """
    if any(_is_code(m) for m in REDIRECT_TARGET.findall(command)):
        return True
    for part in re.split(r"[;&|\n]+", command):
        try:
            words = shlex.split(part, comments=True, posix=True)
        except ValueError:
            words = part.split()
        if not words:
            continue
        tool, args = Path(words[0]).name, [w for w in words[1:] if not w.startswith("-")]
        if tool == "touch" and any(_is_code(a) for a in args):
            return True
        if tool in ("cp", "mv", "install", "ln") and args and _is_code(args[-1]):
            return True
        in_place = any(w.startswith("-i") or w == "--in-place" for w in words[1:])
        if tool in ("sed", "perl") and in_place and any(_is_code(a) for a in args):
            return True
    return False


def arf_subcommands(command: str) -> list[str]:
    """The arf subcommands a shell command line would run, as 'verb' or 'verb-noun'.

    The guard calls this twice: on the line as written, and on the line with quotes and brackets
    taken away. The second reading finds a command that is wrapped, as in ``bash -c "arf confirm"``.
    """
    try:
        tokens = shlex.split(command, comments=True, posix=True)
    except ValueError:
        tokens = command.split()
    found: list[str] = []
    for i, token in enumerate(tokens):
        name = Path(token).name
        if name != "arf" and not (os.name == "nt" and name.casefold() in ("arf.exe", "arf.cmd", "arf.bat")):
            continue
        words: list[str] = []
        skip = False
        for t in tokens[i + 1 :]:
            if t in (";", "&&", "||", "|", "&") or len(words) == 2:
                break
            if skip:  # the value of --as
                skip = False
            elif t == "--as":
                skip = True
            elif not t.startswith("-"):
                words.append(t)
        if not words:
            found.append("")
        elif (
            words[0]
            in ("brief", "review", "finding", "job", "change", "exposure", "skills", "task", "todo", "panel")
            and len(words) > 1
        ):
            found.append(f"{words[0]}-{words[1]}")
        else:
            found.append(words[0])
    return found


def _is_one_arf_call(command: str) -> bool:
    """True for a single arf invocation with nothing chained, piped or redirected around it."""
    if re.search(r"[;&|`\n<>]|\$\(", command):
        return False
    first = command.strip().split(maxsplit=1)
    return bool(first) and Path(first[0]).name == "arf"


def _literal_command(raw: str) -> bool:
    """Permit quoted research text, including multiline reports, in one command."""
    quote = ""
    escape = False
    for char in raw:
        if escape:
            escape = False
        elif quote == "'":
            if char == quote:
                quote = ""
        elif char == "\\":
            escape = True
        elif char in "$`":
            return False
        elif quote:
            if char == quote:
                quote = ""
        elif char in ("'", '"'):
            quote = char
        elif char in ";&|()<>*?[]{}#\n\r":
            return False
    return not quote and not escape


def _role_check(role: str, root: Path, cwd: Path, tool: str, args: dict[str, Any]) -> str:
    """Bind a managed host's acting role to its ARF calls."""
    if tool in WRITE_TOOLS or tool in ("Read", "Grep", "Glob", "LS"):
        name = args.get("file_path") or args.get("notebook_path") or args.get("path") or "."
        return permissions.file_issue(root, cwd / str(name), role, writing=tool in WRITE_TOOLS)
    if role != permissions.LEAD and tool in ("Agent", "Task"):
        return "Team assignments belong to the Research Lead."
    if tool != "Bash":
        if role in permissions.REVIEWERS and tool not in (*QUIET_TOOLS, "WebFetch", "WebSearch", "Fetch"):
            return "Review roles can inspect files and submit their own reports only."
        return ""
    raw = str(args.get("command", ""))
    if role not in permissions.REVIEWERS and not re.search(r"\barf\b|--as\b", raw):
        return ""
    try:
        words = shlex.split(raw)
        if not words or words[0] != "arf" or not _literal_command(raw):
            return "Use a single literal arf command for this role."
        actor, command = permissions.acting_role(words[1:], "")
    except ValueError:
        return "Use one arf command and a single acting role."
    if actor and actor != role:
        return f"This session acts as {role}. Use your own role."
    if not command or command[0].startswith("-"):
        return "Name one arf command."
    verb, sub = command[0], command[1] if len(command) > 1 else ""
    if (
        role in permissions.REVIEWERS
        and (verb, sub) == ("skills", "show")
        and any(word.startswith("--") for word in command[2:])
    ):
        return "Ask the Research Lead to obtain a required skill."
    if verb == "memory" and (sub == "export" or "--researcher" in command):
        return "The researcher reviews and exports private study notes on the page."
    if role != permissions.LEAD and not actor and not permissions.read_only(verb, sub):
        return f"Specify your own role with arf --as {role}."
    return permissions.command_issue(role, verb, sub)


def decide(hook: dict[str, Any]) -> tuple[str, str]:
    """Return ("allow", "") or ("deny", reason) for one PreToolUse payload."""
    cwd = Path(str(hook.get("cwd") or "."))
    root = Kernel.find_root(cwd)
    if root is None:
        return ALLOW  # not an ARF project: this plugin stays out of the way
    tool = str(hook.get("tool_name", ""))
    tool_input = hook.get("tool_input") or {}
    identity = str(hook.get("agent_type") or "").removeprefix("arf:")
    if not identity and hook.get("agent_id"):
        identity = "unassigned"
    if not identity and hook.get("session_id"):
        identity = permissions.LEAD
    if (
        not identity
        and tool == "Bash"
        and any(
            cmd.startswith("todo-") and cmd not in ("todo-list", "todo-show")
            for cmd in arf_subcommands(str(tool_input.get("command", "")))
        )
    ):
        return "deny", "Task changes need a named ARF session."
    if identity:
        if identity not in (permissions.LEAD, *permissions.TEAMS):
            if tool in ("Read", "Grep", "Glob", "LS") and (
                issue := _role_check(identity, root, cwd, tool, tool_input)
            ):
                return "deny", issue
            if tool not in QUIET_TOOLS:
                return "deny", "Use a named ARF team for this study."
        elif issue := _role_check(identity, root, cwd, tool, tool_input):
            return "deny", issue
    kernel = Kernel.open(root)
    try:
        state = kernel.state()
        design_done = all(kernel.gate_is_current(state, k) for k in range(spec.DESIGN_STAGE + 1))
    except KernelError as exc:
        if tool in QUIET_TOOLS:
            return ALLOW
        return "deny", f"{exc} Nothing may change until the researcher has looked at it."
    finally:
        # A live SQLite handle prevents the setup test from removing its temporary study on Windows.
        kernel.store.close()
    record = (root / RECORD_DIR).resolve()
    stopped = ""
    if state.closed:
        stopped = f"The researcher has closed the project ({state.closed}). Nothing more is done unless they reopen it."
    elif state.paused:
        stopped = "The researcher has paused the project. Wait until they resume it."

    if os.name == "nt" and tool.casefold() in ("powershell", "cmd", "shell"):
        return "deny", "This Windows study needs Claude Code's Git Bash tool for guarded ARF commands."

    if tool in WRITE_TOOLS:
        raw = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        target = (cwd / raw).resolve() if raw else None
        if (
            target is not None
            and (issue := permissions.file_issue(root, cwd / raw, identity or permissions.LEAD, writing=True))
            and not (target == record or record in target.parents)
        ):
            return "deny", issue
        if target is not None and (target == record or record in target.parents):
            return "deny", "The project record is written only by the kernel. Use the arf commands."
        if stopped:
            return "deny", stopped
        if target is not None and target.suffix.lower() in spec.CODE_SUFFIXES and not design_done:
            return "deny", NO_CODE
        return ALLOW

    if tool == "Bash":
        command = str(tool_input.get("command", ""))
        if "researcher-files" in command.casefold():
            try:
                words = shlex.split(command)
            except ValueError:
                words = []
            if (
                not words
                or words[0] not in {"arf", "cat", "ls", "head", "tail", "wc", "sha256sum", "pdfinfo"}
                or not _literal_command(command)
            ):
                return (
                    "deny",
                    "Read study uploads with the file tools or arf todo read. Keep originals unchanged.",
                )
        subs = arf_subcommands(command)
        # Also read the line with quotes and brackets taken away, so that a researcher command
        # spelled inside program text, as in pty.spawn(["arf", "confirm"]), is still seen.
        plain = re.sub(r"""["'`,()\[\]{}=]""", " ", command)
        for sub in subs + arf_subcommands(plain):
            if sub in spec.RESEARCHER_PROGRAMS:
                if sub == "codex":
                    return (
                        "deny",
                        "Only the researcher can sign in to Codex. Ask them to run arf codex login.",
                    )
                return (
                    "deny",
                    "This is the researcher's: the web page, and the choice to move to a new version of the "
                    "skill library. Ask the researcher.",
                )
            if sub in spec.USER_COMMANDS:
                return (
                    "deny",
                    f"Only the researcher runs 'arf {sub}', in their own terminal. Ask them to run it. "
                    "If your text only mentions the command, say it in other words.",
                )
        if (subs or arf_subcommands(plain)) and (
            PTY_WORDS.search(command) or any(Path(w).name in PTY_TOOLS for w in _words(command))
        ):
            return "deny", (
                "Do not run arf inside a pretend terminal. Its menu and the researcher's decisions "
                "are for the researcher, in their own terminal."
            )
        if _names_the_page(command):
            return "deny", PAGE
        if "arf_kernel" in command:
            return "deny", "Do not call the kernel's code directly. Use the arf commands."
        if re.search(r"\.arf\b", command):
            return "deny", "Do not touch the project record directly. Use the arf commands."
        plain_read = len(subs) == 1 and subs[0] in spec.READ_COMMANDS and _is_one_arf_call(command)
        if stopped and len(subs) == 1 and subs[0] in ("handoff", "memory") and _is_one_arf_call(command):
            try:
                _, words = permissions.acting_role(shlex.split(command)[1:], "")
                plain_read = words == ["handoff"] or (
                    len(words) >= 2
                    and words[0] == "memory"
                    and words[1]
                    in (
                        "recall",
                        "semantic",
                        "search",
                        "pending",
                        "conflicts",
                        "history",
                        "health",
                        "failures",
                        "conversation",
                        "timeline",
                    )
                )
            except ValueError:
                plain_read = False
        if stopped and not plain_read:
            return "deny", stopped + " Use 'arf status' for the current state."
        if not design_done and shell_writes_code(command):
            return "deny", NO_CODE
        return ALLOW

    if tool in ("WebFetch", "Fetch"):
        url = str(tool_input.get("url", ""))
        if _names_the_page(url):
            return "deny", PAGE
        if literature.excluded_publisher(url=url):
            return (
                "deny",
                "This study excludes MDPI sources. Use an eligible publisher or proceedings record.",
            )
    if stopped and tool not in QUIET_TOOLS:
        return "deny", stopped
    return ALLOW


def run(stdin_text: str) -> tuple[int, str]:
    """Handle one hook call. Returns (exit code, text for stdout)."""
    hook = json.loads(stdin_text)
    decision, reason = decide(hook)
    if decision == "allow" and hook.get("tool_name") in ("Agent", "Task"):
        from . import checklist

        study = Kernel.find_root(Path(str(hook.get("cwd") or ".")))
        if study:
            args = hook.get("tool_input") or {}
            team = str(args.get("subagent_type", "")).removeprefix("arf:")
            try:
                with closing(Kernel.open(study).store) as store:
                    checklist.delegate(
                        Kernel(study, store), team, args.get("prompt") or args.get("description") or ""
                    )
            except (KernelError, OSError, ValueError) as exc:
                decision, reason = "deny", str(exc)
    if decision == "allow":
        return 0, ""
    root = Kernel.find_root(Path(str(hook.get("cwd") or ".")))
    if root is not None:
        try:
            kernel = Kernel.open(root)
            with closing(kernel.store):
                kernel.record_denial(str(hook.get("tool_name", "")), reason)
        except Exception:  # noqa: BLE001 - a failed note must not turn a deny into an allow
            pass
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    return 0, json.dumps(output)
