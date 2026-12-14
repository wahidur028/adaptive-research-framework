"""Study assistant preferences and catalogs from the installed host programs."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import codex_host, home, host, local_models
from .codex_rpc import AppServer, ProtocolError

SETUP_REQUIRED = "Choose an assistant and model in Settings, then save your selection."
LABELS = {"claude": "Claude Code", "codex": "Codex", **local_models.LABELS}
MODEL_KEYS = {"claude": "model", "codex": "codex_model", "ollama": "ollama_model", "vllm": "vllm_model"}
MODEL_NAMES = {
    **{name: local_models.MODEL for name in local_models.PORTS},
    "claude": re.compile(r"[A-Za-z0-9][A-Za-z0-9._\[\]:-]{0,79}"),
    "codex": re.compile(r"[A-Za-z0-9][A-Za-z0-9._/\[\]:-]{0,127}"),
}


@dataclass(frozen=True)
class Choice:
    host: str
    model: str
    mode: str = "tools"
    port: int = 0

    def target(self) -> local_models.Target:
        target = local_models.Target.configured(self.host)
        if self.port != target.port or self.mode not in ("tools", "chat"):
            raise local_models.LocalError(
                "The local endpoint or mode changed. Review this study's assistant again."
            )
        return target


def local_choice(host: str, model: str, mode: str, port: int | None = None) -> Choice:
    if mode not in ("chat", "tools") or not local_models.allowed(host, model):
        raise local_models.LocalError("Select a served local model and choose Research tools or Chat only.")
    target = local_models.Target.configured(host)
    if port is not None and (type(port) is not int or port != target.port):
        raise local_models.LocalError("Local port changed. Refresh models and review the destination.")
    return Choice(host, model, mode, target.port)


def selected() -> Choice:
    # Older launchers may specify an explicit host. The current installer sets none.
    saved = home.choice("assistant")
    assistant = saved if saved is not None else os.environ.get("ARF_DEFAULT_ASSISTANT", "")
    if not isinstance(assistant, str) or assistant not in LABELS:
        return Choice("", "")
    if assistant in local_models.PORTS:
        if not model_for(assistant):
            return Choice("", "")
        port = home.choice(assistant + "_port")
        return Choice(
            assistant,
            model_for(assistant),
            home.setting(assistant + "_mode", "chat"),
            port if type(port) is int else local_models.PORTS[assistant],
        )
    return Choice(assistant, model_for(assistant))


def model_for(assistant: str) -> str:
    model = home.setting(MODEL_KEYS[assistant])
    return model if MODEL_NAMES[assistant].fullmatch(model) else ""


def _options(rows: object, host: str) -> list[list[str]]:
    names: dict[str, str] = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or row.get("hidden"):
            continue
        value = (row.get("model") or row.get("id")) if host == "codex" else row.get("value")
        if (
            not isinstance(value, str)
            or not MODEL_NAMES[host].fullmatch(value)
            or (host == "claude" and value == "default")
        ):
            continue
        label = row.get("displayName")
        names.setdefault(value, " ".join(label.split())[:100] if isinstance(label, str) and label else value)
    return [[value, label] for value, label in names.items()]


class ClaudeUnavailable(OSError):
    pass


def claude_program(which: Callable[[str], str | None] = shutil.which) -> str | None:
    """Finder may not inherit the shell PATH, and Windows must avoid npm batch wrappers."""
    if platform.system() == "Windows":
        return host.windows_provider("claude", which)
    found = which("claude")
    if platform.system() != "Darwin":
        return found
    if found and Path(found).is_absolute():
        return found
    for folder in (Path.home() / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")):
        path = folder / "claude"
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def require_claude(program: str) -> str:
    if platform.system() == "Windows":
        path = claude_program() if program in ("claude", "claude.exe") else host.native_exe(program)
        if not path:
            raise ClaudeUnavailable("Install the native Claude Code CLI (claude.exe), then restart ARF.")
        return path
    if platform.system() == "Darwin" and program == "claude":
        found = claude_program()
        if not found:
            raise ClaudeUnavailable("Install Claude Code on your Mac, then restart ARF.")
        return found
    return program


def _claude_catalog(program: str) -> tuple[list[list[str]], str]:
    program = require_claude(program)
    # The Agent SDK reads the same initialization response before submitting a prompt.
    packet = {
        "type": "control_request",
        "request_id": "arf-models",
        "request": {"subtype": "initialize", "hooks": None},
    }
    done = subprocess.run(
        [
            program,
            "--print",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--no-session-persistence",
            "--strict-mcp-config",
        ],
        input=json.dumps(packet) + "\n",
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=12,
        check=False,
    )
    for line in done.stdout.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            continue
        response = message.get("response") if isinstance(message, dict) else None
        if not isinstance(response, dict) or response.get("request_id") != "arf-models":
            continue
        body = response.get("response")
        models = _options(body.get("models"), "claude") if isinstance(body, dict) else []
        if models:
            return models, ""
    raise ProtocolError("Claude Code did not return its model list.")


def _codex_catalog(program: str) -> tuple[list[list[str]], str]:
    with AppServer(program, Path.home()) as server:
        account = server.call("account/read", {"refreshToken": False})
        rows: list[Any] = []
        cursor = None
        for _ in range(8):
            params: dict[str, Any] = {"limit": 50, "includeHidden": False}
            if cursor:
                params["cursor"] = cursor
            page = server.call("model/list", params)
            if not isinstance(page.get("data"), list):
                raise ProtocolError("Codex did not return its model list.")
            rows.extend(page["data"])
            next_cursor = page.get("nextCursor")
            if not isinstance(next_cursor, str) or not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
        models = _options(rows, "codex")
        if not models:
            raise ProtocolError("Codex returned no selectable models.")
        note = ""
        if account.get("requiresOpenaiAuth") is True and not account.get("account"):
            note = f"Sign in to Codex before you send a study message. Open a terminal and run {codex_host.LOGIN}"
        return models, note


class Catalogs:
    def __init__(self, which: Callable[[str], str | None]) -> None:
        self.which = which
        self.lock = threading.Lock()
        self.cached: dict[str, tuple[str, float, list[list[str]], str]] = {}

    def get(self, assistant: str, refresh: bool = False) -> dict[str, Any]:
        label = LABELS[assistant]
        if assistant in local_models.PORTS:
            issue = ""
            port = local_models.PORTS[assistant]
            names = []
            try:
                target = local_models.Target.configured(assistant)
                port = target.port
                names = local_models.models(target)
                if not names:
                    issue = f"{target.label} has no eligible models. Load a local chat model and refresh."
            except local_models.LocalError as exc:
                issue = str(exc)
            return {
                "assistant": assistant,
                "model": model_for(assistant),
                "available": bool(names),
                "options": [[v, v] for v in names],
                "live": bool(names),
                "issue": issue,
                "port": port,
                "mode": home.setting(assistant + "_mode", "chat"),
            }
        program = self.which(assistant)
        if platform.system() == "Windows":
            program = host.native_exe(program)
        models: list[list[str]] = []
        issue = ""
        if program is None:
            issue = f"{label} was not found on this computer."
            if assistant == "codex" and (codex_host.target() or platform.system() in ("Darwin", "Windows")):
                issue = codex_host.MISSING
            elif assistant == "claude" and platform.system() == "Windows":
                issue = "Install the native Claude Code CLI (claude.exe), then restart ARF."
        else:
            with self.lock:
                previous = self.cached.get(assistant)
            if previous and not refresh and previous[0] == program and time.monotonic() < previous[1]:
                _, _, models, issue = previous
            else:
                try:
                    models, issue = (_codex_catalog if assistant == "codex" else _claude_catalog)(program)
                except (OSError, subprocess.SubprocessError, ProtocolError):
                    if assistant == "codex" and codex_host.target():
                        issue = (
                            "ARF could not read the Codex model list. Refresh models or select Set up Codex."
                        )
                    else:
                        issue = f"{label} could not provide its model list. Check its setup or use its default model."
                with self.lock:
                    self.cached[assistant] = (
                        program,
                        time.monotonic() + (120 if models else 10),
                        models,
                        issue,
                    )
        return {
            "assistant": assistant,
            "model": model_for(assistant),
            "available": program is not None,
            "options": [["", f"Use the {label} default"], *models],
            "live": bool(models),
            "issue": issue,
        }
