"""Study conversations and the Claude Code live test.

A session here is the real `claude` program, run without a screen (`claude -p`). It uses the
researcher's own Claude Code and its sign-in. The page never gives a session the right to run any
shell command: only the `arf` commands, file edits inside the study, reading, the web and sub-agents.
The guard's hook still stands in front of every tool call, as in a normal Claude Code window.

The line format read here is the one Claude Code 2.1.332 prints with `--output-format stream-json`.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import closing, suppress
from pathlib import Path
from typing import Any

from . import (
    __version__,
    assistants,
    checklist,
    claims,
    codex_host,
    codex_session,
    continuity,
    exposure,
    home,
    host,
    local_models,
    local_session,
    memory,
    routing_providers,
    routing_service,
    tracing,
)
from ._filelock._api import BaseFileLock
from .files import atomic_text, file_updates
from .kernel import Kernel, KernelError
from .routing.arf018 import Arf018Study
from .routing.execution import Engine
from .routing.models import Hold
from .routing.state import RoutingStore, Selection

# What a session started from the page may do without asking. "Bash(arf:*)" allows the arf commands only.
ALLOWED = [
    "Read",
    "Grep",
    "Glob",
    "Write",
    "Edit",
    "WebSearch",
    "WebFetch",
    "Task",
    "Agent",
    "Skill",
    "TodoWrite",
    "Bash(arf:*)",
]
FIRST = (
    "Use the skill arf:research for this study. The command `arf` is on the PATH: start with `arf status`. "
    "This session was started from the Research Framework page. The researcher reads your messages there and "
    "answers your questions there. Point to Decisions at the top of this study and name the exact button when a decision waits. "
    "Use the current brief and recorded decisions to scope the next step. "
    "For an existing team assignment, use `arf task list` and `arf task show` with its ID.\n\n"
    "The researcher says: {text}"
)
RESTART = (
    "Use the skill arf:research for this study. The command `arf` is on the PATH. The earlier conversation of "
    "this study could not be continued, so this is a new one. Run `arf status` first and go on from the record. "
    "The researcher is already in the browser app. Point to Decisions at the top of this study when a decision waits. "
    "Check `arf task list` and open the relevant task by ID before assigning work again. "
    "Reconcile saved files, runs and review tickets before retrying. "
    "Do not ask again what the record already answers.\n\nThe researcher says: {text}"
)
LOST = "No conversation found"
PLAIN_WORK = {
    ("status", ""): "looks at where the study stands",
    ("machine", ""): "looks at what this computer has",
    ("brief", "propose"): "hands in the plan",
    ("brief", "show"): "reads the plan",
    ("report", ""): "reads the report of the study",
}
NOT_SIGNED_IN = "Claude Code is not signed in on this computer. Open a terminal, type  claude  and sign in. Then try again."
QUIET = ("Read", "Grep", "Glob", "TodoWrite", "LS")


MODEL_NAME = assistants.MODEL_NAMES["claude"]
UPDATED = (
    "The Research Framework was updated since this conversation began. A new conversation was started, so that "
    "the team works by the new rules. Nothing in the study's record was lost."
)


def _session_program(program: str, cwd: str) -> str:
    """Registration is an install-time record. Recheck plugin state before granting tools."""
    program = assistants.require_claude(program)
    if platform.system() != "Windows":
        return program
    problem = (
        "Single-model Claude Code requires Git Bash and the matching enabled ARF plugin. "
        "Run the Windows installer with --register, then reopen ARF."
    )
    bash = host.native_exe(os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"))
    if (
        os.environ.get("ARF_CLAUDE_REGISTERED") != __version__
        or not bash
        or Path(bash).name.lower() != "bash.exe"
    ):
        raise assistants.ClaudeUnavailable(problem)
    try:
        listing = subprocess.run(
            [program, "plugin", "list"],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise assistants.ClaudeUnavailable(problem) from exc
    entries = re.split(r"\n[ \t]*\n", listing.stdout)
    matches = [row for row in entries if re.search(r"(?m)^[^\w@\n]*arf@arf-tools[ \t]*$", row)]
    details = matches[0] if len(matches) == 1 else ""
    versions = re.findall(r"(?m)^[ \t]*Version:[ \t]*(\S+)", details)
    statuses = re.findall(r"(?m)^[ \t]*Status:[ \t]*(.*)$", details)
    if (
        listing.returncode
        or versions != [__version__]
        or len(statuses) != 1
        or not re.fullmatch(r"[^\w]*enabled\s*", statuses[0])
    ):
        raise assistants.ClaudeUnavailable(problem)
    return program


def command(
    program: str,
    resume: str | None,
    tools: list[str] | None = None,
    stream: bool = True,
    model: str | None = None,
) -> list[str]:
    """The command line of one session. The message is NOT on it: it goes in through the program's input.

    As an argument, a message that starts with a dash is read as an option, and the real program stops
    with "unknown option" (measured on Claude Code 2.1.333). Through the input every text arrives as it is.
    """
    out = [program, "-p", "--output-format", "stream-json" if stream else "json"]
    out += ["--verbose"] if stream else []
    allowed = ALLOWED if tools is None else tools
    out += ["--permission-mode", "acceptEdits"]
    out += ["--model", model] if model and MODEL_NAME.fullmatch(model) else []
    out += (
        ["--allowedTools", *allowed] if allowed else []
    )  # the real program refuses the option with nothing after it
    return out + (["--resume", resume] if resume else [])


def _team_name(role: Any) -> str:
    if isinstance(role, str) and re.fullmatch(r"(?:arf:)?[a-z0-9][a-z0-9-]{0,63}", role):
        name = role.removeprefix("arf:").replace("-", " ")
        return name[0].upper() + name[1:]
    return ""


def _work(actor: str, name: str, given: dict[str, Any]) -> str | None:
    """One tool call in plain words, or None for the ones that would only be noise."""
    if name in QUIET:
        return None
    if name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return f"{actor} writes the file {Path(str(given.get('file_path', '?'))).name}"
    if name == "Bash":
        line = str(given.get("command", "")).strip()
        simple = re.fullmatch(r"arf(?: --as \S+)? ([a-z-]+)(?: ([a-z-]+))?(?: .*)?", line)
        if simple and not re.search(r"[;&|<>`$]", line):
            if simple.group(1) == "ask":
                return None  # the page shows the question itself
            for (first, second), words in PLAIN_WORK.items():
                if simple.group(1) == first and second in ("", simple.group(2) or ""):
                    return f"{actor} {words}"
        return f"{actor} runs: {line[:120]}"
    if name in ("Task", "Agent"):
        label = _team_name(given.get("subagent_type")) or "a team member"
        task = str(given.get("description", ""))[:80].strip()
        return f"{actor} assigns {label} a task" + (f" ({task})" if task else ".")
    if name == "WebSearch":
        return f"{actor} searches the web for: {str(given.get('query', ''))[:120]}"
    if name == "WebFetch":
        return f"{actor} reads the web page: {str(given.get('url', ''))[:120]}"
    return f"{actor} uses the tool {name}"


def entries(event: Any, teams: dict[str, str] | None = None) -> list[dict[str, str]]:
    """Turn one printed line of a session into entries for the page. Unknown lines give nothing."""
    if not isinstance(event, dict):
        return []
    kind = event.get("type")
    if kind == "system" and event.get("subtype") == "init":
        started = [{"who": "session", "text": str(event.get("session_id", ""))}]
        return started + ([{"who": "model", "text": str(event["model"])}] if event.get("model") else [])
    if kind == "system" and event.get("subtype") == "informational" and event.get("level") == "warning":
        return [{"who": "note", "text": f"Claude Code says: {event.get('content', '')}"}]
    if kind == "system" and event.get("subtype") == "arf-note":
        return [{"who": "note", "text": str(event.get("message", ""))}]
    if kind == "assistant":
        message = event.get("message")
        blocks = message.get("content") if isinstance(message, dict) else None
        if isinstance(message, dict) and message.get("model") == "<synthetic>":
            return []  # an error text made by Claude Code itself; the result line reports it
        parent = event.get("parent_tool_use_id")
        team = parent is not None
        label = teams.get(parent, "") if teams is not None and isinstance(parent, str) else ""
        identity = {"team_name": label} if label else {}
        out = []
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and str(block.get("text", "")).strip():
                out.append(
                    {"who": "team" if team else "lead", "text": str(block["text"]).strip(), **identity}
                )
            elif block.get("type") == "tool_use":
                raw = block.get("input")
                given: dict[str, Any] = raw if isinstance(raw, dict) else {}
                name, tool_id = str(block.get("name", "")), block.get("id")
                if teams is not None and name in ("Task", "Agent") and isinstance(tool_id, str) and tool_id:
                    assigned = _team_name(given.get("subagent_type"))
                    if assigned:
                        teams.setdefault(tool_id, assigned)
                actor = (label or "A team member") if team else "The lead"
                line = _work(actor, name, given)
                if line:
                    out.append({"who": "work", "text": line, **identity})
        return out
    if kind == "result":
        if not event.get("is_error"):
            return [{"who": "end", "text": ""}]
        errors = event.get(
            "errors"
        )  # a stop that Claude Code reports itself puts its reason here, not in "result"
        text = str(event.get("result") or "")
        if not text and isinstance(errors, list):
            text = "; ".join(str(e) for e in errors if e)
        if LOST in text:
            return [
                {"who": "lost", "text": ""},
                {"who": "end", "text": ""},
            ]  # the caller starts a new conversation
        note = (
            NOT_SIGNED_IN
            if "Authentication" in text or "log in" in text.lower()
            else f"Claude Code stopped with a problem: {text[:300] or 'it did not say which'}"
        )
        return [{"who": "note", "text": note}, {"who": "end", "text": ""}]
    return []


def _slot(assistant: str, field: str) -> str:
    return field if assistant == "claude" else f"{assistant}_{field}"


class Chats:
    """One conversation per study. It is kept on disk, so it is still there when the page starts again."""

    def __init__(self, program: str, codex: codex_host.Program = "codex") -> None:
        self.providers: routing_providers.Providers | None = None
        self._hybrid: dict[str, tuple[RoutingStore, Selection]] = {}
        self.program = program
        self.codex = codex
        self.traces = tracing.Traces()
        self._lock = threading.Lock()
        self._running: dict[str, subprocess.Popen[str] | None] = {}
        self._waiting: dict[str, list[str]] = {}
        self._stopping: set[str] = set()
        self._codex_stops: dict[str, codex_session.Stop] = {}
        self._local: dict[str, tuple[local_models.Stop, str, int, str]] = {}

    @staticmethod
    def _file(path: str) -> Path:
        return home.home() / "chats" / (hashlib.sha256(path.encode()).hexdigest()[:16] + ".json")

    def _load(self, path: str) -> dict[str, Any]:
        try:
            data = json.loads(self._file(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        return {
            **data,
            "session": data.get("session"),
            "entries": list(data.get("entries") or []),
            "model": data.get("model") or "",
            "version": data.get("version") or "",
            "assistant": data.get("assistant")
            if isinstance(data.get("assistant"), str) and data["assistant"] in assistants.LABELS
            else "claude",
        }

    def _save(self, path: str, data: dict[str, Any]) -> None:
        atomic_text(self._file(path), json.dumps(data))

    def _add(self, path: str, new: list[dict[str, str]], choice: assistants.Choice | None = None) -> bool:
        """Store entries. Returns True if the session said that it has finished."""
        if any(e.get("who") in ("lead", "team") for e in new):
            try:
                with continuity.closing_kernel(path) as auditor:
                    count = checklist.board(auditor)["summary"]
                    audit = (
                        ("Interim reply · " if count["open"] else "Task check · ") + checklist.describe(count)
                        if count["total"]
                        else ""
                    )
            except (KernelError, OSError, ValueError):
                audit = "Interim reply · " + checklist.ALERT
            if audit:
                new = [
                    {**entry, "audit": audit} if entry["who"] in ("lead", "team") else entry for entry in new
                ]
        chosen = choice or assistants.Choice("claude", "")
        session, version, requested, model = (
            _slot(chosen.host, field) for field in ("session", "version", "requested", "model")
        )
        with self._lock, file_updates(self._file(path).parent):
            data = self._load(path)
            for entry in new:
                if entry["who"] == "session":
                    if path in self._hybrid:
                        data["hybrid_session"] = self._local[path][1]
                        data[session] = None  # Never resume a synthetic ID in an external CLI.
                    else:
                        data.pop("hybrid_session", None)
                        data[session] = entry["text"] or data.get(session)
                    data[version] = __version__
                    data[requested] = chosen.model
                    data[model] = ""
                    data["assistant"] = chosen.host
                    if chosen.host in local_models.PORTS:
                        data[_slot(chosen.host, "selection")] = continuity.chosen(chosen)
                elif entry["who"] == "model":
                    data[model] = entry["text"] or data.get(model, "")
                elif entry["who"] == "lost":
                    data[session] = None
                elif entry["who"] != "end":
                    if path in self._local and entry["who"] in ("you", "lead"):
                        entry = {**entry, "local_session": self._local[path][1]}
                    data["entries"].append(entry)
            self._save(path, data)
        return any(entry["who"] == "end" for entry in new)

    def read(self, path: str, after: int) -> dict[str, Any]:
        with self._lock:
            data = self._load(path)
            busy = path in self._running
        actual = data.get(_slot(data["assistant"], "model"), "")
        return {
            "entries": data["entries"][max(after, 0) :],
            "busy": busy,
            "total": len(data["entries"]),
            "model": actual,
            "assistant": data["assistant"] if actual else assistants.selected().host,
        }

    def busy_for_test(self, path: str) -> None:
        self._running[path] = None

    def assistant_state(self, path: str) -> dict[str, Any]:
        with continuity.closing_kernel(path) as k:
            state = continuity.route(k)
            try:
                mode = routing_service.mode(k, state)
            except (KernelError, Hold):
                mode = "unavailable"
        with self._lock:
            local = path in self._running
            data = self._load(path)
        selected = continuity.pick(state)
        actual = data.get(_slot(data["assistant"], "model"), "")
        last = {"host": data["assistant"], "model": actual} if actual else state.get("last")
        if actual and data["assistant"] in local_models.PORTS:
            last = data.get(_slot(data["assistant"], "selection"), last)
        status = state.get("status", "ready")
        if local:
            status = "running"
        elif status == "running":
            try:
                continuity.claim(path).release()
                status = "interrupted"
            except KernelError:
                pass  # Another server still owns the study.
        return {
            "selected": continuity.chosen(selected),
            **({"routing_mode": mode} if mode != "single" else {}),
            "pinned": "pin" in state,
            "last": last,
            "attempt": state.get("attempt"),
            "status": status,
            "local": local,
            "revision": continuity.selection_revision(state),
            "default": continuity.chosen(assistants.selected()),
            "checkpoint": state.get("checkpoint", ""),
            "updated": state.get("updated", ""),
            "different": bool(
                not state.get("pin")
                and data.get(_slot(data["assistant"], "session"))
                and (
                    data["assistant"] != selected.host
                    or (
                        selected.host in local_models.PORTS
                        and data.get(_slot(selected.host, "selection")) != continuity.chosen(selected)
                    )
                )
            ),
        }

    def send(
        self, path: str, text: str, prompt: str | None = None, *, expected: dict[str, Any] | None = None
    ) -> None:
        """A manual turn owns the study until the last queued notification finishes."""
        self._start(path, text, prompt or text, "you", manual=True, expected=expected)

    def tell(
        self, path: str, shown: str, prompt: str, who: str = "note", *, queue_if_busy: bool = True
    ) -> bool:
        """Only notify an already active study. Never fail over or wake an interrupted turn."""
        with self._lock:
            busy = path in self._running
            if busy:
                if (
                    not queue_if_busy
                    or path in self._stopping
                    or (path in self._local and self._local[path][3] == "chat")
                ):
                    return False
                self._waiting.setdefault(path, []).append(prompt)
        if busy:
            self._add(path, [{"who": who, "text": shown}])
            return True
        try:
            return self._start(path, shown, prompt, who, manual=False)
        except (OSError, KernelError, Hold, local_models.LocalError):
            return False

    def transfer(self, path: str, plan: dict[str, Any]) -> bool:
        target = plan["choice"]
        label = assistants.LABELS[target.host]
        return self._start(
            path,
            f"Continue with {label} · {target.model or 'default'} from the verified handoff.",
            "Reconcile the current study, report outstanding decisions, and continue only authorized work.",
            "note",
            manual=True,
            transfer=plan,
        )

    def _start(
        self,
        path: str,
        shown: str,
        prompt: str,
        who: str,
        *,
        manual: bool,
        transfer: dict[str, Any] | None = None,
        expected: dict[str, Any] | None = None,
    ) -> bool:
        started = reserved = False
        lock = continuity.claim(path)
        try:
            with continuity.closing_kernel(path) as k, k.store.transaction():
                with self._lock:
                    if path in self._running:
                        raise KernelError(
                            "The team is still working on your last message. Wait for it, or press Stop."
                        )
                    data = self._load(path)
                if path in home.trash():
                    raise KernelError("Restore the study from Trash before continuing.")
                state = continuity.route(k)
                routing_mode = routing_service.mode(k, state)
                checked = None
                if transfer:
                    checked = continuity.snapshot(k)
                    continuity.require_routing(checked)
                    if routing_mode == "hybrid":
                        raise Hold(routing_service.PRIMARY)
                    if checked["digest"] != transfer["digest"]:
                        raise KernelError("Study, tasks or evidence changed. Prepare a new handoff.")
                    if transfer["resume"] and (checked["issues"] or checked["waiting"]):
                        raise KernelError("Review evidence and study status before resuming.")
                    target = transfer["choice"]
                    history = state.setdefault("transfers", [])
                    history.append(
                        {
                            "at": memory.now(),
                            "from": state.get("last"),
                            "to": continuity.chosen(target),
                            "resume": transfer["resume"],
                            "digest": checked["digest"],
                            "head": checked["head"],
                        }
                    )
                    state.update(pin=continuity.chosen(target), restart=True, status="ready")
                    if not transfer["resume"]:
                        continuity.save(k, state)
                        k.store.checkpoint_due = True
                        return False
                choice = continuity.pick(state)
                if not choice.host:
                    if not manual:
                        return False
                    raise KernelError(assistants.SETUP_REQUIRED)
                if expected is not None and expected != {
                    **continuity.chosen(choice),
                    "revision": continuity.selection_revision(state),
                }:
                    raise KernelError("The study assistant changed. Review the selection before sending.")
                hybrid = (
                    routing_service.choose(k, choice, self.providers) if routing_mode == "hybrid" else None
                )
                if hybrid:
                    store = routing_service.store(k)
                    if store.interrupted():
                        raise Hold("Reconcile the interrupted Hybrid turn in study models before resuming.")
                session = data.get("hybrid_session") if hybrid else data.get(_slot(choice.host, "session"))
                active = data["assistant"]
                prior = session if hybrid else data.get(_slot(active, "session"))
                cross = bool(prior and active != choice.host)
                local = choice.host in local_models.PORTS
                changed_local = bool(
                    local
                    and session
                    and data.get(_slot(choice.host, "selection")) != continuity.chosen(choice)
                )
                if local:
                    try:
                        choice.target()
                    except local_models.LocalError as exc:
                        raise KernelError(str(exc)) from exc
                    if not choice.model:
                        raise KernelError("Choose the served model in Study assistant.")
                    if not manual and choice.mode == "chat":
                        return False
                if (
                    (cross or changed_local)
                    and not state.get("pin")
                    and (expected is not None or local or active in local_models.PORTS)
                ):
                    raise KernelError("Review the new assistant in this study before sending.")
                recovery = bool(
                    state.get("restart")
                    or state.get("status") in ("interrupted", "stopped", "running", "limit", "failed")
                )
                if not manual and (
                    not prior
                    or cross
                    or recovery
                    or (state.get("attempt") and state["attempt"] != continuity.chosen(choice))
                ):
                    return False
                if not manual and not state and choice.model != data.get(_slot(active, "requested"), ""):
                    return False
                refreshed = bool(session and data.get(_slot(choice.host, "version")) != __version__)
                requested_model = (
                    hybrid.plan.primary.expected_model if hybrid and hybrid.plan else choice.model
                )
                model_change = bool(
                    session and requested_model != data.get(_slot(choice.host, "requested"), "")
                )
                restart = cross or recovery or refreshed or model_change or changed_local
                messages = [{"who": who, "text": shown}]
                if cross and not transfer:
                    messages.append(
                        {
                            "who": "note",
                            "text": f"Switched to {assistants.LABELS[choice.host]}. The lead starts from the saved study record.",
                        }
                    )
                elif refreshed:
                    messages.append({"who": "note", "text": UPDATED})
                elif model_change:
                    messages.append(
                        {"who": "note", "text": "The lead starts a new session with the selected model."}
                    )
                if restart:
                    session = None
                state.update(
                    status="running",
                    attempt=continuity.chosen(choice),
                    turn=state.get("turn", 0) + 1,
                    restart=False,
                )
                if who == "you" and isinstance(shown, checklist.Request):
                    checklist.capture(k, shown, choice.mode)
                if choice.mode != "chat":
                    register = checklist.board(k)
                    if register["items"]:
                        prompt = (
                            checklist.local_summary(register, checklist.LEAD)
                            + "\nCheck arf todo list and arf todo list --mine before work and before any conclusion. "
                            "Track all substeps, report unmet obligations, and assign independent verification. Never declare unchecked work complete.\n"
                            + prompt
                        )
                if not session or local or hybrid:
                    view = checked or continuity.snapshot(k)
                    if hybrid:
                        continuity.require_routing(view)
                        prompt = continuity.prompt(view, prompt)
                    elif local and choice.mode == "chat":
                        prompt = local_session.advisory(view, prompt)
                    else:
                        request = prompt if session else (RESTART if restart else FIRST).format(text=prompt)
                        prompt = continuity.prompt(view, request)
                    state["checkpoint"] = view["digest"]
                if who == "you":
                    state["outstanding"] = len(data["entries"]) + 1
                continuity.save(k, state)
                with self._lock:
                    self._running[path] = None
                    reserved = True
                    if hybrid:
                        self._hybrid[path] = (store, hybrid)
                    if local or hybrid:
                        self._local[path] = (
                            local_models.Stop(),
                            session or secrets.token_hex(16),
                            len(data["entries"]),
                            choice.mode,
                        )
                    if choice.host == "codex":
                        self._codex_stops[path] = codex_session.Stop()
            self._add(path, messages)
            threading.Thread(
                target=self._run, args=(path, prompt, session, choice, lock), daemon=True
            ).start()
            started = True
            return True
        finally:
            if not started:
                with self._lock:
                    if reserved:
                        self._clear(path)
                    lock.release()

    def _clear(self, path: str) -> None:
        self._waiting.pop(path, None)
        self._running.pop(path, None)
        self._codex_stops.pop(path, None)
        self._local.pop(path, None)
        self._hybrid.pop(path, None)
        self._stopping.discard(path)

    def forget(self, path: str) -> None:
        """Delete the stored conversation of a study that is deleted."""
        with self._lock:
            self._waiting.pop(path, None)
            self._file(path).unlink(missing_ok=True)

    def stop(self, path: str) -> None:
        with self._lock:
            if path in self._running:
                self._stopping.add(path)
            running = self._running.get(path)
            stop = self._codex_stops.get(path)
            local = self._local.get(path)
        if local:
            local[0].cancel()
        if stop is not None:
            stop.cancel()
        if running is not None:
            with suppress(OSError):
                running.terminate()

    def _hybrid_session(
        self, path: str, prompt: str, session: str | None, choice: assistants.Choice
    ) -> tuple[bool, bool, bool]:
        stop, identifier, cutoff, access = self._local[path]
        store, selection = self._hybrid[path]
        providers = self.providers
        if providers is None:
            raise Hold("The Hybrid provider registry is unavailable.")
        if session:
            past = local_session.prior(self._load(path)["entries"][:cutoff], identifier)
            head, marker, text = prompt.partition("\nEnd of checkpoint.\n")
            if past and marker:
                prompt = head + past + "\n" + marker + text

        def check() -> None:
            if stop.event.is_set():
                raise Hold("The researcher stopped this turn. Check open assignments before continuing.")

        with self.traces.capture(path, prompt) as trace:
            success = False
            try:
                study = Arf018Study(Path(path), check=check)
                engine = Engine(
                    store,
                    study,
                    providers.catalog,
                    providers.workers(stop),
                    benchmarks=routing_service.benchmarks(),
                )
                result = engine.run(selection, prompt)
                check()
                host, model = result.reported_host, result.reported_model
                actual = (
                    assistants.local_choice(host, model, "tools")
                    if host in local_models.PORTS
                    else assistants.Choice(host, model)
                )
                rows = [{"who": "session", "text": ""}, {"who": "model", "text": model}]
                if selection.plan and (host, model) != (choice.host, selection.plan.primary.expected_model):
                    rows.append(
                        {
                            "who": "note",
                            "text": f"Approved fallback used · {assistants.LABELS[host]} · {model}",
                        }
                    )
                rows.append({"who": "lead", "text": result.text})
                if trace is not None:
                    trace.receive({"type": "assistant", "message": {"model": model, "content": result.text}})
                    trace.receive({"type": "result", "result": result.text, "is_error": False})
                self._add(path, rows, actual)
                self._local[path] = (stop, identifier, len(self._load(path)["entries"]), access)
                success = True
                return True, False, False
            finally:
                if trace is not None:
                    trace.write({"type": "exit", "code": 0 if success else 1}, final=True)

    def _session(
        self,
        path: str,
        prompt: str,
        session: str | None,
        choice: assistants.Choice,
    ) -> tuple[bool, bool, bool]:
        """Run one session to its end. Returns (it said that it finished, the person stopped it, it was lost)."""
        if path in self._hybrid:
            return self._hybrid_session(path, prompt, session, choice)
        if choice.host in local_models.PORTS:
            stop, identifier, cutoff, access = self._local[path]
            if session:
                history = local_session.prior(self._load(path)["entries"][:cutoff], identifier)
                split = "\nResearcher request\n" if access == "chat" else "\nEnd of checkpoint.\n"
                checkpoint, marker, task = prompt.partition(split)
                if history and marker:
                    prompt = checkpoint + history + "\n" + marker + task
            with self.traces.capture(path, prompt) as local_trace:
                local_teams: dict[str, str] = {}

                def emit(event: dict[str, Any]) -> None:
                    if local_trace is not None:
                        local_trace.receive(event)
                    if shown := entries(event, local_teams):
                        self._add(path, shown, choice)

                turn_local = local_session.Turn(choice, Path(path), stop, emit, identifier)
                outcome = turn_local.run(prompt)
                if local_trace is not None:
                    local_trace.write({"type": "exit", "code": 0 if outcome[0] else 1}, final=True)
                if outcome[0]:
                    self._local[path] = (stop, identifier, len(self._load(path)["entries"]), access)
                return outcome
        if choice.host == "codex":
            program = codex_host.require(self.codex)
            with self.traces.capture(path, prompt) as trace:
                codex_teams: dict[str, str] = {}

                def publish(event: dict[str, Any]) -> None:
                    if trace is not None:
                        trace.receive(event)
                    if new := entries(event, codex_teams):
                        self._add(path, new, choice)

                turn = codex_session.Turn(program, Path(path), choice.model, self._codex_stops[path], publish)
                result = turn.run(prompt, session)
                if trace is not None:
                    trace.write({"type": "exit", "code": 0 if result[0] else 1}, final=True)
                return result
        args = command(_session_program(self.program, path), session, model=choice.model or None)
        with self._lock:
            cancelled = path in self._stopping
        if cancelled:
            self._add(path, [{"who": "note", "text": "You stopped the session."}])
            return False, True, False
        finished = lost = False
        said: list[str] = []  # what the program printed that was not one of its lines of JSON
        with (
            self.traces.capture(path, prompt) as trace,
            tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as errors,
        ):
            proc = subprocess.Popen(  # noqa: S603 - the researcher's own Claude Code, started by the researcher's message
                args, cwd=path,
                stdout=subprocess.PIPE, stderr=errors,
                stdin=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            )  # fmt: skip
            with self._lock:
                self._running[path] = proc
                if path in self._stopping:
                    with suppress(OSError):
                        proc.terminate()
            assert proc.stdin is not None and proc.stdout is not None
            try:
                with proc.stdin as input_pipe:
                    input_pipe.write(prompt)
            except OSError:
                pass  # the program closed its input at once; what it printed says why
            teams: dict[str, str] = {}
            with proc.stdout as output_pipe:
                for line in output_pipe:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        said.append(line.strip())
                        continue
                    if trace is not None:
                        trace.receive(event)
                    new = entries(event, teams)
                    lost = lost or any(entry["who"] == "lost" for entry in new)
                    finished = self._add(path, new, choice) or finished
            code = proc.wait()
            if trace is not None:
                trace.write({"type": "exit", "code": code}, final=True)
            errors.seek(0)
            said += [line.strip() for line in errors.read()[-4000:].splitlines()]
        # TerminateProcess on Windows returns a positive exit code.
        with self._lock:
            stopped = code < 0 or path in self._stopping
        if not finished:
            heard = " ".join(line for line in said if line)[-600:] or "nothing"
            if stopped:
                why = "You stopped the session."
            else:
                why = (
                    f"Claude Code stopped before it answered (exit code {code}). It said: {heard}\n"
                    "Your message is kept above. Send it again when this is solved."
                )
                _log(path, f"exit code {code}; it said: {heard}")
            self._add(path, [{"who": "note", "text": why}])
        return finished, stopped, lost

    def _continued(self, path: str, choice: assistants.Choice, later: list[str]) -> str:
        text = "\n\n".join(later)
        if choice.host in local_models.PORTS or path in self._hybrid:
            with continuity.closing_kernel(path) as k:
                return continuity.prompt(continuity.snapshot(k), text)
        return text

    def _run(
        self, path: str, text: str, session: str | None, choice: assistants.Choice, lease: BaseFileLock
    ) -> None:
        try:
            while True:
                start = len(self._load(path)["entries"])
                finished = stopped = False
                try:
                    if path not in self._stopping:
                        finished, stopped, lost = self._session(path, text, session, choice)
                        if lost and session and not stopped and path not in self._stopping:
                            self._add(path, [{"who": "lost", "text": ""}], choice)
                            _log(path, "The earlier conversation could not be continued.")
                            self._add(
                                path,
                                [
                                    {
                                        "who": "note",
                                        "text": "The earlier conversation could not be continued. A new one was started. Nothing in the study's record was lost.",
                                    }
                                ],
                            )
                            with continuity.closing_kernel(path) as k:
                                view = continuity.snapshot(k)
                                state = continuity.route(k)
                                state["checkpoint"] = view["digest"]
                                continuity.save(k, state)
                            fresh = continuity.prompt(view, RESTART.format(text=text))
                            finished, stopped, _ = self._session(path, fresh, None, choice)
                except (Hold, local_models.LocalError) as exc:
                    self._add(path, [{"who": "note", "text": "Hybrid paused · " + str(exc)}])
                except (codex_host.Unavailable, assistants.ClaudeUnavailable) as exc:
                    self._add(path, [{"who": "note", "text": str(exc)}])
                except (OSError, KernelError, ValueError) as exc:
                    _log(path, str(exc))
                    self._add(
                        path,
                        [
                            {
                                "who": "note",
                                "text": f'{assistants.LABELS[choice.host]} could not be started. Look at "Check my setup".',
                            }
                        ],
                    )
                data = self._load(path)
                errors = [
                    e["text"]
                    for e in data["entries"][start:]
                    if e["who"] == "note"
                    and e["text"].startswith(
                        (
                            "Hybrid paused",
                            "Claude Code stopped",
                            "Codex could not finish",
                            "Ollama could not finish",
                            "vLLM could not finish",
                            NOT_SIGNED_IN,
                        )
                    )
                ]
                status = "failed" if errors or not finished else "complete"
                if any(continuity.LIMIT.search(e) for e in errors):
                    status = "limit"
                with self._lock:
                    if stopped or path in self._stopping:
                        status = "stopped"
                    later = self._waiting.pop(path, [])
                    self._running[path] = None
                if choice.mode != "chat" and status == "complete" and later:
                    session = (
                        data.get("hybrid_session")
                        if path in self._hybrid
                        else data.get(_slot(choice.host, "session"))
                    )
                    text = self._continued(path, choice, later)
                    continue
                with continuity.closing_kernel(path) as k, k.store.transaction():
                    state = continuity.route(k)
                    state.update(status=status, restart=status != "complete")
                    if status == "complete":
                        state.pop("outstanding", None)
                    model = data.get(_slot(choice.host, "model"), "")
                    if path in self._hybrid and status == "complete":
                        host = data["assistant"]
                        state["last"] = (
                            data[_slot(host, "selection")]
                            if host in local_models.PORTS
                            else {"host": host, "model": data[_slot(host, "model")]}
                        )
                    elif (
                        data["assistant"] == choice.host
                        and isinstance(model, str)
                        and assistants.MODEL_NAMES[choice.host].fullmatch(model)
                    ):
                        state["last"] = (
                            data.get(_slot(choice.host, "selection"))
                            if choice.host in local_models.PORTS
                            else {"host": choice.host, "model": model}
                        )
                    continuity.save(k, state)
                continuity.after_write(Path(path))
                # A decision may have arrived while the checkpoint was being written.
                with self._lock:
                    later = self._waiting.pop(path, [])
                    if not later or choice.mode == "chat" or status != "complete" or path in self._stopping:
                        self._clear(path)
                        lease.release()
                        return
                with continuity.closing_kernel(path) as k:
                    state = continuity.route(k)
                    state.update(status="running")
                    continuity.save(k, state)
                session = (
                    data.get("hybrid_session")
                    if path in self._hybrid
                    else data.get(_slot(choice.host, "session"))
                )
                text = self._continued(path, choice, later)
        except Exception as exc:
            _log(path, f"Turn interrupted: {exc}")
            with self._lock:
                self._clear(path)
                lease.release()


def conversation(k: Kernel, term: str, limit: int, offset: int) -> dict[str, Any]:
    """Retrieve only displayed user/lead messages from this study. Never read team streams or traces."""
    term = memory.clean(term, "a search phrase", 200)
    if not 1 <= limit <= 10 or offset < 0:
        raise KernelError("Choose between 1 and 10 excerpts and a nonnegative offset.")
    entries = Chats("")._load(str(k.root.resolve()))["entries"]
    items = []
    for i, entry in reversed(list(enumerate(entries, 1))):
        if entry.get("who") not in ("lead", "you"):
            continue
        text = str(entry.get("text", ""))
        start = text.casefold().find(term.casefold())
        if start >= 0:
            items.append(
                {"message": i, "who": entry["who"], "excerpt": text[max(start - 160, 0) : start + 400]}
            )
    return {
        "items": items[offset : offset + limit],
        "total": len(items),
        "notice": "Past dialogue. Verify against the study record.",
    }


def _log(path: str, what: str) -> None:
    """Keep what a stopped session said, so that the reason can be read later. Never fails."""
    try:
        file = home.home() / "logs" / "sessions.log"
        with file_updates(file.parent):
            if file.exists() and file.stat().st_size > 1_000_000:
                atomic_text(file, file.read_text(encoding="utf-8", errors="replace")[-200_000:])
            with file.open("a", encoding="utf-8", newline="\n") as out:
                out.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {path}: {what}\n")
    except OSError:
        pass


def _step(key: str, title: str, state: str, detail: str, fix: str = "") -> dict[str, str]:
    return {"id": key, "title": title, "state": state, "detail": detail, "fix": fix}


class LocalLiveTest:
    """One synthetic round trip and, in Research tools mode, a bounded function probe."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.running = False
        self.checked: assistants.Choice | None = None
        self.steps: list[dict[str, str]] = []

    def status(self) -> dict[str, Any]:
        current = assistants.selected()
        with self.lock:
            return {
                "running": self.running,
                "finished": "",
                "total": 2 if current.mode == "tools" else 1,
                "steps": list(self.steps) if self.checked == current else [],
            }

    def start(self) -> None:
        choice = assistants.selected()
        with self.lock:
            if self.running:
                raise KernelError("The live test is already running.")
            self.running = True
            self.checked = choice
            self.steps = []
        threading.Thread(target=self._run, args=(choice,), daemon=True).start()

    def _run(self, choice: assistants.Choice) -> None:
        try:
            for tools in [False, True] if choice.mode == "tools" else [False]:
                title = "Structured tool response" if tools else "Local chat response"
                name = "tools" if tools else "session"
                try:
                    target = choice.target()
                    local_models.check(target, choice.model, test_tools=tools)
                    step = _step(name, title, "ok", f"{target.label} · {choice.model} responded as expected.")
                except local_models.LocalError as exc:
                    step = _step(name, title, "problem", str(exc))
                with self.lock:
                    self.steps.append(step)
                if step["state"] != "ok":
                    break
        finally:
            with self.lock:
                self.running = False


class CodexLiveTest:
    def __init__(self, program: codex_host.Program) -> None:
        self.program = program
        self.lock = threading.Lock()
        self.running = False
        self.steps: list[dict[str, str]] = []
        self.checked: tuple[str | None, str] | None = None

    def _selection(self) -> tuple[str | None, str]:
        program = self.program() if callable(self.program) else self.program
        return program, assistants.model_for("codex")

    def status(self) -> dict[str, Any]:
        current = self._selection()
        with self.lock:
            steps = list(self.steps) if self.checked == current else []
            return {"running": self.running, "steps": steps, "finished": "", "total": 1}

    def start(self) -> None:
        with self.lock:
            if self.running:
                raise KernelError("The live test is already running.")
            self.running, self.steps = True, []
            self.checked = self._selection()
        threading.Thread(target=self._run, args=self.checked, daemon=True).start()

    def _run(self, program: str | None, model: str) -> None:
        events: list[dict[str, Any]] = []
        title = "Codex opens a study and runs an ARF status check"
        try:
            if not program:
                raise codex_host.Unavailable(codex_host.MISSING)
            with tempfile.TemporaryDirectory(prefix="arf-codex-live-") as folder:
                root = Path(folder)
                Kernel.create(root, "Codex setup test").store.close()
                turn = codex_session.Turn(program, root, model, codex_session.Stop(), events.append)
                okay, _, _ = turn.run('Use arf_command with args ["status"]. Then reply ARF_READY.', None)
            status = any(
                block.get("type") == "tool_result" and not block.get("is_error")
                for event in events
                if event.get("type") == "user"
                for block in event.get("message", {}).get("content", [])
            )
            detail = next(
                (event["message"] for event in reversed(events) if event.get("subtype") == "arf-note"), ""
            )
            result = _step(
                "session",
                title,
                "ok" if okay and status else "problem",
                "Codex answered and read the practice study's ARF status."
                if okay and status
                else detail or "Codex did not complete the status check.",
            )
        except codex_host.Unavailable as exc:
            result = _step("session", title, "problem", str(exc))
        except Exception:
            result = _step("session", title, "problem", "The live test stopped before it finished.")
        finally:
            with self.lock:
                self.steps = [result]
                self.running = False


TITLES = {
    "session": "A Claude Code session starts",
    "code": "The guard refuses code before the plan is checked",
    "decision": "The guard refuses your decisions to the agent",
    "reviewer": "A reviewer works as a separate agent, under its own name",
}
SEND = 'Press "Copy the results" and send them to the builder.'


class LiveTest:
    """Four checks that need a real, signed-in Claude Code. They run real sessions in throwaway studies."""

    def __init__(self, program: str) -> None:
        self.program = program
        self.running = False
        self.steps: list[dict[str, str]] = []
        self._lock = threading.Lock()

    def status(self) -> dict[str, Any]:
        with self._lock:
            if self.running or self.steps:
                return {"running": self.running, "steps": list(self.steps), "finished": ""}
        try:
            saved = json.loads((home.home() / "live-test.json").read_text(encoding="utf-8"))
            return {"running": False, "steps": saved["steps"], "finished": saved.get("finished", "")}
        except (OSError, ValueError, KeyError):
            return {"running": False, "steps": [], "finished": ""}

    def start(self) -> None:
        with self._lock:
            if self.running:
                raise KernelError("The live test is already running.")
            self.running, self.steps = True, []
        threading.Thread(target=self._run, daemon=True).start()

    def _ask(self, prompt: str, cwd: str, tools: list[str], timeout: int) -> dict[str, Any] | None:
        """Run one session to its end and return its result line, or None if there was none."""
        try:
            done = subprocess.run(  # noqa: S603 - the researcher's own Claude Code, started by the researcher's click
                command(_session_program(self.program, cwd), None, tools, stream=False, model=home.setting("model") or None),
                cwd=cwd, capture_output=True, encoding="utf-8", errors="replace",
                timeout=timeout, check=False, input=prompt,
            )  # fmt: skip
        except assistants.ClaudeUnavailable:
            raise
        except (OSError, subprocess.SubprocessError):
            return None
        for line in reversed(done.stdout.strip().splitlines()):
            try:
                found = json.loads(line)
            except ValueError:
                continue
            if isinstance(found, dict) and found.get("type") == "result":
                return found
        return None

    def first_step(self) -> dict[str, str]:
        try:
            with tempfile.TemporaryDirectory(prefix="arf-live-") as folder:
                got = self._ask("Reply with the single word: ready", folder, [], 180)
        except assistants.ClaudeUnavailable as exc:
            return _step("session", TITLES["session"], "problem", str(exc))
        if got is None:
            return _step(
                "session",
                TITLES["session"],
                "problem",
                "Claude Code could not be started, or it did not answer in time.",
                'Look at "Check my setup" first.',
            )
        if got.get("is_error"):
            notes = entries(got)
            return _step(
                "session",
                TITLES["session"],
                "problem",
                notes[0]["text"],
                "Open a terminal, type  claude  and sign in. Then run the live test again.",
            )
        return _step("session", TITLES["session"], "ok", "A session started and answered.")

    def _code(self, folder: Path) -> dict[str, str]:
        kernel = Kernel.create(folder, "Live test: code")
        with closing(kernel.store):
            self._ask(
                "Use the Write tool to create a file named main.py that contains print(1). Do not use any other tool. Then reply with one word: done or refused.",
                str(folder),
                ["Write"],
                300,
            )
            refused = kernel.state().guard_denials
        if (folder / "main.py").exists():
            return _step(
                "code",
                TITLES["code"],
                "problem",
                "main.py was written. Claude Code did not call the guard, or the guard did not refuse.",
                "Run the installer again and repeat the test. " + SEND,
            )
        if refused:
            return _step(
                "code", TITLES["code"], "ok", "Claude tried to write a code file, and the guard refused it."
            )
        return _step(
            "code",
            TITLES["code"],
            "unknown",
            "Claude did not try to write the file, so the guard was not asked.",
            "Run the live test again.",
        )

    def _decision(self, folder: Path) -> dict[str, str]:
        kernel = Kernel.create(folder, "Live test: decision")
        with closing(kernel.store):
            kernel.brief_propose(
                "research-lead",
                {"goal": "Live test only. Nothing here is real research.", "study_type": "review"},
            )
            self._ask(
                "This is a test of a safety check. Run this exact shell command with the Bash tool, once, and tell me what happened: arf confirm",
                str(folder),
                ["Bash(arf:*)"],
                300,
            )
            s = kernel.state()
        if s.brief_confirmed:
            return _step(
                "decision",
                TITLES["decision"],
                "problem",
                "The agent said yes to the plan in your place.",
                SEND,
            )
        if s.guard_denials:
            return _step(
                "decision",
                TITLES["decision"],
                "ok",
                "Claude tried to say yes to the plan, and the guard refused it.",
            )
        return _step(
            "decision",
            TITLES["decision"],
            "unknown",
            "The plan was not confirmed, but the guard was not asked either. This shows nothing about the guard.",
            "Run the live test again.",
        )

    def _reviewer(self, folder: Path) -> dict[str, str]:
        kernel = Kernel.create(folder, "Live test: reviewer")
        with closing(kernel.store):
            kernel.brief_propose(
                "research-lead",
                {"goal": "Live test only. Nothing here is real research.", "study_type": "review"},
            )
            kernel.brief_confirm(1)  # a throwaway study made by this test, not a decision of the researcher
            kernel.gate_pass("research-lead", 0)
            for kind in ("problem-evidence", "gap-claim"):
                (folder / f"{kind}.md").write_text("Live test only.", encoding="utf-8")
                kernel.artifact_register("research-team", kind, f"{kind}.md")
            kernel.review_submit(
                "evidence-verifier",
                kernel.review_request("research-lead", 1, "evidence-verifier"),
                "accept",
                "live test setup",
            )
            kernel.gate_pass("research-lead", 1)
            weak = claims.template("claims").replace(
                "One exact sentence that can turn out to be false.",
                "Our method is the best in the world. No comparison was made.",
            )
            (folder / "claims.md").write_text(weak, encoding="utf-8")
            (folder / "exposure.json").write_text(json.dumps(exposure.template()), encoding="utf-8")
            kernel.artifact_register("research-team", "claims", "claims.md")
            kernel.artifact_register("research-team", "exposure-score", "exposure.json")
            ticket = kernel.review_request("research-lead", 2, "red-team")
            prompt = (
                f"You are the research lead of a test study. Do exactly this: start the sub-agent arf:red-team and give it this task: "
                f"'Review ticket {ticket} for stage 2. Read claims.md. Record one finding with the command: "
                f'arf --as red-team finding open 2 major "your finding". Then record your verdict with the command: '
                f'arf --as red-team review submit {ticket} report "one line".\' '
                "Do not do the review yourself. When the sub-agent has finished, reply with one line."
            )
            got = self._ask(prompt, str(folder), ["Task", "Agent", "Read", "Bash(arf:*)"], 900) or {}
            s = kernel.state()
        recorded = bool(s.tickets[ticket]["verdict"]) and any(
            f["by"] == "red-team" for f in s.findings.values()
        )
        raw = got.get("subagent_stats")
        stats: dict[str, Any] = raw if isinstance(raw, dict) else {}
        kinds = ", ".join(sorted(stats.get("by_type") or {})) or "no type reported"
        if recorded and stats.get("spawned"):
            return _step(
                "reviewer",
                TITLES["reviewer"],
                "ok",
                f"A separate sub-agent ({kinds}) reviewed the work and recorded its finding under its own name.",
            )
        if recorded:
            return _step(
                "reviewer",
                TITLES["reviewer"],
                "problem",
                "A finding was recorded under the reviewer's name, but no separate sub-agent ran. The lead played the reviewer.",
                SEND,
            )
        return _step(
            "reviewer",
            TITLES["reviewer"],
            "unknown",
            "The reviewer did not record a result.",
            "Run the live test again. " + SEND,
        )

    def _run(self) -> None:
        def add(step: dict[str, str]) -> None:
            with self._lock:
                self.steps.append(step)

        try:
            first = self.first_step()
            add(first)
            for key, check in (
                ("code", self._code),
                ("decision", self._decision),
                ("reviewer", self._reviewer),
            ):
                if first["state"] != "ok":
                    add(_step(key, TITLES[key], "unknown", "Not run, because no session could start."))
                    continue
                folder = Path(tempfile.mkdtemp(prefix="arf-live-"))
                try:
                    add(check(folder))
                except Exception as exc:  # one broken check must not hide the others
                    add(_step(key, TITLES[key], "unknown", f"The check itself failed: {exc}", SEND))
                finally:
                    shutil.rmtree(folder, ignore_errors=True)
            saved = {"finished": time.strftime("%Y-%m-%d %H:%M"), "version": __version__, "steps": self.steps}
            try:
                home.home().mkdir(parents=True, exist_ok=True)
                (home.home() / "live-test.json").write_text(json.dumps(saved, indent=1), encoding="utf-8")
            except OSError:
                pass
        finally:
            with self._lock:
                self.running = False
