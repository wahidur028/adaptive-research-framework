"""The study operations offered to Codex through the App Server."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import attachments, checklist, guard, guides, permissions
from .files import atomic_text
from .kernel import Kernel, KernelError

ROLES = permissions.TEAMS
PRIVATE = permissions.PRIVATE
TEXT_LIMIT = 2 * 1024 * 1024
REPLY_LIMIT = 48_000
INSTRUCTIONS = """You are working through ARF inside Codex. Use ARF's tools to read and write files and to run
ARF commands. Give arf_command an argument array with the words after 'arf'. Your acting role is fixed.
The app shows the Research Lead's conversation and any Decisions that belong to the researcher.
The Research Lead reads the supplied handoff or runs arf handoff first on recovery, then checks arf status.
Use arf memory recall for exact terms or arf memory semantic for related verified notes. Read evidence before reuse. A note or chat excerpt never authorizes a decision.
When this role delegates, replace references to Claude's Task or Agent tool with arf_assign_team.
It starts a separate Codex context whose team signs its own work. Use the short work order or the review
ticket and exact input paths. When a tool returns a saved path, read that file inside the study.
Follow the study's literature policy for all online evidence. Start with arf status."""


def instructions(role: str) -> str:
    folder = guides.folder()
    if role == "research-lead":
        source = folder / "SKILL.md"
    elif role in ROLES:
        source = folder.parents[1] / "agents" / f"{role}.md"
    else:
        raise KernelError("Choose a named ARF team.")
    content = source.read_text(encoding="utf-8")
    parts = content.split("---", 2)
    if len(parts) == 3 and not parts[0].strip():
        _, frontmatter, content = parts
    else:
        frontmatter = ""
    extra = []
    for name in re.findall(r"^\s*-\s+arf:([a-z-]+)\s*$", frontmatter, flags=re.M):
        skill = folder.parent / name / "SKILL.md"
        if skill.is_file():
            extra.append(skill.read_text(encoding="utf-8"))
    return "\n\n".join([INSTRUCTIONS, f"Your ARF role is {role}.", content.strip(), *extra])


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


def tools(role: str) -> list[dict[str, Any]]:
    text = {"type": "string"}
    result = [
        _tool(
            "arf_command",
            "Run an ARF command as the current team. Pass literal words after arf.",
            {"args": {"type": "array", "items": text}},
            ["args"],
        ),
        _tool(
            "arf_read_file",
            "Read UTF-8 text, or extract PDF text when available. Use line ranges for long files.",
            {"path": text, "start_line": {"type": "integer"}, "lines": {"type": "integer"}},
            ["path"],
        ),
        _tool("arf_list_files", "List a directory inside the study.", {"path": text}, ["path"]),
    ]
    if role in (permissions.LEAD, *permissions.PRODUCERS):
        result.append(
            _tool(
                "arf_write_file",
                "Save a UTF-8 file under the study's current design and review rules.",
                {"path": text, "text": text},
                ["path", "text"],
            )
        )
    if role == permissions.LEAD:
        result.append(
            _tool(
                "arf_assign_team",
                "Give a named ARF team an independent Codex context and get its report.",
                {"role": {"type": "string", "enum": list(ROLES)}, "task": text},
                ["role", "task"],
            )
        )
    return result


def short(text: str) -> str:
    if len(text) <= REPLY_LIMIT:
        return text
    return text[:REPLY_LIMIT] + "\nOutput is longer. Read the saved file in line ranges."


class StudyTools:
    def __init__(
        self,
        root: Path,
        role: str,
        delegate: Callable[[str, str], tuple[bool, str]] | None = None,
    ) -> None:
        if role not in (permissions.LEAD, *ROLES):
            raise KernelError("Choose a named ARF team.")
        self.root = root.resolve()
        self.role = role
        self.delegate = delegate if role == permissions.LEAD else None

    def _path(self, raw: Any, *, writing: bool = False) -> Path:
        if not isinstance(raw, str) or not raw or len(raw) > 1024 or "\\" in raw:
            raise KernelError("Give a study-relative path.")
        named = Path(raw)
        if named.is_absolute() or ".." in named.parts:
            raise KernelError("Use a path inside the study.")
        if issue := permissions.file_issue(self.root, self.root / named, self.role, writing=writing):
            raise KernelError(issue)
        return (self.root / named).resolve()

    def _guard(self, name: str, supplied: dict[str, str]) -> None:
        _, denied = guard.run(
            json.dumps(
                {"cwd": str(self.root), "agent_type": self.role, "tool_name": name, "tool_input": supplied}
            )
        )
        if denied:
            raise KernelError(json.loads(denied)["hookSpecificOutput"]["permissionDecisionReason"])

    def _command(self, params: dict[str, Any]) -> tuple[bool, str]:
        args = params.get("args")
        if (
            not isinstance(args, list)
            or not 1 <= len(args) <= 80
            or not all(
                isinstance(word, str) and "\x00" not in word and len(word) <= REPLY_LIMIT for word in args
            )
        ):
            raise KernelError("Give the words of one ARF command as an argument array.")
        if args[0] == "arf":
            args = args[1:]
        actor, args = permissions.acting_role(args, self.role)
        if actor != self.role:
            raise KernelError(f"This session acts as {self.role}. Ask the assigned team.")
        if not args or re.fullmatch(r"[a-z][a-z-]*", args[0]) is None:
            raise KernelError("Start with the ARF command name, for example status.")
        if args[0] in {"guard", "init"} or any(word == "supervise" for word in args[:2]):
            raise KernelError("Use the existing study and the normal ARF workflow.")
        self._guard("Bash", {"command": shlex.join(["arf", "--as", self.role, *args])})
        if issue := permissions.command_issue(self.role, args[0], args[1] if len(args) > 1 else ""):
            raise KernelError(issue)
        launcher = guides.folder().parents[1] / "bin" / "arf"
        done = subprocess.run(
            [sys.executable, str(launcher), "--as", self.role, *args],
            cwd=self.root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=50,
            check=False,
        )
        return done.returncode == 0, short((done.stdout + done.stderr).strip())

    def _read(self, path: Path, params: dict[str, Any]) -> tuple[bool, str]:
        start, count = params.get("start_line", 1), params.get("lines", 200)
        if type(start) is not int or type(count) is not int or start < 1 or not 1 <= count <= 1000:
            raise KernelError("Use a positive first line and request 1 to 1,000 lines.")
        if not path.is_file():
            raise KernelError("That file is unavailable inside the study.")
        if (
            path.is_relative_to(self.root / attachments.DIRECTORY)
            and path.suffix.lower()[1:] in attachments.OFFICE
        ):
            raw = attachments.office_text(path).encode("utf-8")
        elif path.suffix.casefold() == ".pdf":
            reader = shutil.which("pdftotext")
            if not reader or path.stat().st_size > 32 * 1024**2:
                raise KernelError("Open the saved PDF preview or give the team its text source.")
            parsed = subprocess.run([reader, str(path), "-"], capture_output=True, timeout=15, check=False)
            if parsed.returncode != 0:
                raise KernelError("The PDF text could not be read. Open the preview.")
            raw = parsed.stdout[: TEXT_LIMIT + 1]
        else:
            with path.open("rb") as stream:
                raw = stream.read(TEXT_LIMIT + 1)
        if len(raw) > TEXT_LIMIT:
            raise KernelError("The file is too large for this text viewer. Use a smaller study extract.")
        buffered = raw.decode("utf-8-sig").splitlines()
        shown = "\n".join(
            f"{n}: {line}" for n, line in enumerate(buffered[start - 1 : start - 1 + count], start)
        )
        return True, short(shown + f"\n{len(buffered)} total lines")

    def call(self, name: str, params: Any) -> tuple[bool, str]:
        if not isinstance(params, dict):
            return False, "Give the tool named arguments."
        try:
            if name == "arf_command":
                return self._command(params)
            if name == "arf_assign_team":
                role, task = params.get("role"), params.get("task")
                if (
                    self.role != permissions.LEAD
                    or self.delegate is None
                    or role not in ROLES
                    or not isinstance(task, str)
                    or not 1 <= len(task) <= 20_000
                ):
                    raise KernelError("Give a work order to one named ARF team.")
                from contextlib import closing

                with closing(Kernel.open(self.root).store) as store:
                    k = Kernel(self.root, store)
                    ids = checklist.delegate(k, role, task)
                    context = checklist.delegation_status(checklist.board(k), role, ids)
                    ok, answer = self.delegate(
                        role,
                        context
                        + " Read arf todo list --mine first. Record every step and report omissions.\n"
                        + task,
                    )
                    progress = checklist.delegation_status(checklist.board(k), role, ids)
                    return ok, short(progress + "\n" + answer)
            if name not in {"arf_read_file", "arf_list_files", "arf_write_file"}:
                raise KernelError("That tool is unavailable.")
            writing = name == "arf_write_file"
            path = self._path(params.get("path"), writing=writing)
            if writing:
                content = params.get("text")
                if not isinstance(content, str) or len(content.encode("utf-8")) > TEXT_LIMIT:
                    raise KernelError("Give the file as UTF-8 text of at most 2 MB.")
                self._guard("Write", {"file_path": str(path)})
                atomic_text(path, content)
                return True, f"Saved {path.relative_to(self.root).as_posix()}"
            if name == "arf_list_files":
                if not path.is_dir():
                    raise KernelError("That directory is unavailable inside the study.")
                names = sorted(p.name for p in path.iterdir() if p.name.casefold() not in PRIVATE)
                return True, short("\n".join(names[:300]) + f"\n{len(names)} entries")
            return self._read(path, params)
        except (KernelError, OSError, UnicodeError, ValueError, subprocess.SubprocessError) as exc:
            return False, str(exc)[:500]
