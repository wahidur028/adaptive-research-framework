"""Explicit Hybrid enrollment and dispatch. Reading saved grants never starts a provider."""

from __future__ import annotations

import errno
import json
import os
import re
import secrets
import stat
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from . import assistants, home, windows_access
from . import local_models as lm
from .files import atomic_text, file_updates
from .routing.claude import ALIASES, FULL_MODEL, ClaudeWorker, resolves
from .routing.codex import CodexWorker
from .routing.execution import bind
from .routing.local import LocalWorker
from .routing.models import HOSTS, LEAD, Hold, Outcome, Target, Unavailable, Worker, WorkRequest
from .routing.policy import Catalog, Grant, digest
from .routing.secure_io import open_evidence

Json = dict[str, Any]
_BAD_STORE = (
    "The saved approvals in routing-providers.json are malformed or unsupported. "
    "Keep the original file and restore a verified copy. No approvals were loaded."
)
_CHANGED = "Model, provider or approval changed. Refresh the provider and review the selection."
_LIMIT = 1024 * 1024
_SHA = r"[0-9a-f]{64}"


def _publish(path: Path, content: str) -> None:
    # A Windows reader pins the old grant file against replacement. Stay within
    # the writer lock and retry the atomic write only, never the provider call.
    for attempt in range(6):
        try:
            atomic_text(path, content)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32) or attempt == 5:
                raise
            time.sleep(0.02 * 2**attempt)


def _unique(pairs: list[tuple[str, Any]]) -> Json:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Hold(_BAD_STORE)
    return obj


def _allowed(target: Target) -> bool:
    host, model = target.host, target.model
    return (
        bool(assistants.MODEL_NAMES[host].fullmatch(model))
        and (host not in lm.PORTS or lm.allowed(host, model))
        and (host != "claude" or model in ALIASES or bool(FULL_MODEL.fullmatch(model)))
    )


def _grant(target: Target, binding: str, identity: str, *, discovery: bool = False) -> Grant:
    """Validate both new approvals and local snapshots. No process or secret belongs in a grant."""
    host = target.host
    if not _allowed(target) or not isinstance(binding, str) or not isinstance(identity, str):
        raise Hold(_BAD_STORE)
    if host in lm.PORTS:
        port = re.fullmatch(r"127\.0\.0\.1:([1-9]\d{0,4})", binding)
        if not port or int(port[1]) > 65535:
            raise Hold(_BAD_STORE)
    elif not re.fullmatch(("codex:" if host == "codex" else "") + _SHA, binding):
        raise Hold("Cannot confirm the signed-in account for Hybrid.")
    if host == "claude" and target.model in ALIASES:
        if not discovery and not resolves(target.model, identity):
            raise Hold(_BAD_STORE)
    elif identity != target.model and not (host == "ollama" and re.fullmatch("sha256:" + _SHA, identity)):
        raise Hold(_BAD_STORE)
    result = Grant(target, binding, identity, tools=True)
    if not result.usable():
        raise Hold(_BAD_STORE)
    return result


def _ollama_ids(endpoint: lm.Target, stop: lm.Stop | None = None) -> dict[str, str]:
    """Detect retags and common aliases when /api/tags reports a content digest."""
    data = lm.request(endpoint, "/api/tags", stop=stop)
    rows = data.get("models")
    if not isinstance(rows, list):
        raise Hold("Refresh the Ollama model list.")
    ids: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = row.get("name", row.get("model"))
        if not isinstance(name, str) or not lm.allowed("ollama", name) or lm.remote(row):
            continue
        sha = row.get("digest")
        if sha is None:
            value = name
        elif isinstance(sha, str) and re.fullmatch("(?:sha256:)?" + _SHA, sha):
            value = "sha256:" + sha.removeprefix("sha256:")
        else:
            continue
        if name in ids and ids[name] != value:
            raise Hold("Ollama lists different identities for the same model.")
        ids[name] = value
    return ids


def _local_error(error: lm.LocalError) -> Hold:
    # Only explicit service availability errors qualify for a user-approved alternative.
    # A dropped chat response, timeout, denial or cancellation is not safe to retry.
    message = str(error)
    if re.match(r"^(Ollama|vLLM) · 127\.0\.0\.1:\d+ returned HTTP (429|503)\. ", message):
        return Unavailable(message)
    cause = error.__context__
    if message.startswith("Cannot reach ") and (
        isinstance(cause, ConnectionRefusedError)
        or isinstance(cause, OSError)
        and cause.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH)
    ):
        return Unavailable(message)
    return Hold(message)


class _Local(LocalWorker):
    """Retain ARF's loopback, protected-key, cancellation and context limits in Hybrid."""

    def __init__(self, grant: Grant, stop: lm.Stop | None, check: Callable[[], None]):
        self.grant = grant
        self.stop = stop
        self.check = check
        self.endpoint = lm.Target.configured(grant.target.host)
        super().__init__(self.endpoint.port)
        if self.binding != grant.binding:
            raise Hold(_CHANGED)

    def _post(self, packet: Json) -> Json:
        model = self.grant.target.model
        if packet["model"] != model or self.endpoint != lm.Target.configured(self.grant.target.host):
            raise Hold(_CHANGED)
        if sum(len(row.get("content") or "") for row in packet["messages"]) > lm.MAX_CONTEXT:
            raise Hold("Too much context. Reduce the selected material or split the assignment.")
        lm.validate(self.endpoint, model, self.stop)
        if self.endpoint.provider == "ollama":
            if _ollama_ids(self.endpoint, self.stop).get(model) != self.grant.identity:
                raise Hold(_CHANGED)
        elif packet.get("tools"):
            packet["parallel_tool_calls"] = False
        # Slow inventory requests may have overlapped revocation or cancellation.
        self.check()
        reply = lm.request(self.endpoint, "/v1/chat/completions", packet, stop=self.stop)
        # LocalWorker validates the complete envelope, role, model and tool-call batch.
        choices = reply.get("choices")
        if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict):
            message = choices[0].get("message")
            if isinstance(message, dict):
                calls = message.get("tool_calls")
                if isinstance(calls, list) and len(calls) > 6:
                    raise Hold("Too many local tool calls. No action was taken.")
                content = message.get("content")
                if isinstance(content, str):
                    if content.lstrip().startswith("<think>"):
                        content = content.partition("</think>")[2]
                    if len(content) > 64000:
                        raise Hold("The local answer exceeded the size limit.")
                    message["content"] = content.strip()
        return reply


def _probe(worker: ClaudeWorker | CodexWorker, target: Target) -> str:
    """Exercise a single synthetic function. No study, host command or user data is in scope."""
    challenge, receipt = secrets.token_hex(8), secrets.token_hex(8)
    called = False

    def echo(name: str, args: Json) -> tuple[bool, str]:
        nonlocal called
        if called or name != "echo_check" or args != {"value": challenge}:
            raise Hold("The selected model did not make the expected diagnostic tool call.")
        called = True
        return True, receipt

    definition = {
        "name": "echo_check",
        "description": "Return a diagnostic receipt for the specified value.",
        "inputSchema": {
            "type": "object",
            "required": ["value"],
            "properties": {"value": {"type": "string"}},
            "additionalProperties": False,
        },
    }
    request = WorkRequest(
        target,
        LEAD,
        "This test requires exactly one real echo_check call followed by the tool's receipt. "
        "Use only that diagnostic function. Never guess a receipt or print a simulated call.",
        f'Call echo_check once with value {challenge}. Pass {{"value":"{challenge}"}}. '
        "Wait for its result. Reply with the exact receipt returned by the tool, not the input value.",
        (definition,),
        echo,
        lambda: None,
    )
    if target.host == "claude":
        # The Claude CLI supplies only StructuredOutput. A native function invocation
        # here would bypass the ARF protocol and must still be rejected by the worker.
        request = replace(
            request,
            instructions=(
                "This is a two-step ARF diagnostic. Use only StructuredOutput. "
                "The operation name is a string field in the response. ARF performs the operation. "
                "Use only the receipt in the supplied history. Never invent one."
            ),
            prompt=f'ARF diagnostic data for operation "echo_check" with value {challenge}.',
        )
    alias = target.host == "claude" and target.model in ALIASES
    outcome = worker.probe_alias(request) if isinstance(worker, ClaudeWorker) and alias else worker(request)
    matches_model = (
        resolves(target.model, outcome.reported_model) if alias else outcome.reported_model == target.model
    )
    if outcome.reported_host != target.host or not matches_model:
        raise Hold("The diagnostic response did not confirm the selected provider and model.")
    if not called:
        raise Hold(
            "Diagnostic tool exchange failed. The model answered without calling echo_check. "
            "No receipt was issued. Check tool support for the selected model."
        )
    if receipt not in outcome.text:
        raise Hold(
            "Diagnostic tool exchange failed. The model called echo_check but omitted its exact receipt."
        )
    return outcome.reported_model


@dataclass(frozen=True)
class _Approved:
    owner: Providers
    grant: Grant
    stop: lm.Stop | None

    @property
    def binding(self) -> str:
        return self.grant.binding

    def __call__(self, request: WorkRequest) -> Outcome:
        used_tool = False
        target = self.grant.target

        def check() -> None:
            request.check()
            if self.stop:
                self.stop.check()
            if request.target != target or self.owner._read().get(target) != self.grant:
                raise Hold(_CHANGED)

        def call(name: str, args: Json) -> tuple[bool, str]:
            nonlocal used_tool
            check()
            used_tool = True
            return request.call(name, args)

        try:
            check()
            worker: Worker = (
                _Local(self.grant, self.stop, check)
                if target.host in lm.PORTS
                else self.owner._cli(target.host, self.binding)
            )
            try:
                actual = Target(target.host, self.grant.expected_model)
                result = worker(replace(request, target=actual, check=check, call=call))
            except lm.LocalError as exc:
                raise _local_error(exc) from None
            check()
            if result.reported_model != self.grant.expected_model or result.reported_host != target.host:
                raise Hold(_CHANGED)
            return result
        except lm.LocalError as exc:
            raise Hold(str(exc)) from None
        except Unavailable:
            if used_tool:
                raise Hold(
                    "The provider stopped after a tool request. Reconcile existing work first."
                ) from None
            raise


class Providers:
    """The catalog is a local snapshot. Only explicit setup and actual dispatch contact a provider."""

    def __init__(self, catalogs: assistants.Catalogs, path: Path | None = None):
        self.catalogs = catalogs
        self.path = path if path is not None else home.home() / "routing-providers.json"

    def _cli(self, host: str, binding: str = "") -> ClaudeWorker | CodexWorker:
        program = self.catalogs.which(host)
        if not program:
            raise Hold("The selected assistant is not installed. Review the assignment.")
        cls = ClaudeWorker if host == "claude" else CodexWorker
        return cls(program, account_binding=binding)

    def _candidates(self, host: str) -> dict[Target, Grant]:
        if type(host) is not str or host not in HOSTS:
            raise Hold("Choose a supported provider.")
        listing = self.catalogs.get(host, refresh=True)
        if listing.get("assistant") != host or not listing.get("live") or listing.get("issue"):
            raise Hold(listing.get("issue") or "Refresh the model list for this provider.")
        ids: dict[str, str] = {}
        if host in lm.PORTS:
            endpoint = lm.Target.configured(host)
            if listing.get("port") != endpoint.port:
                raise Hold(_CHANGED)
            binding = f"127.0.0.1:{endpoint.port}"
            if host == "ollama":
                ids = _ollama_ids(endpoint)
        else:
            binding = self._cli(host).discover_account()
        result = {}
        for model, _ in listing["options"]:
            if not isinstance(model, str) or not 1 <= len(model) <= 240:
                continue
            target = Target(host, model)
            if not _allowed(target) or not Grant(target, binding, model, tools=True).usable():
                continue
            if host == "ollama" and model not in ids:
                continue
            result[target] = _grant(target, binding, ids.get(model, model), discovery=True)
        if not result:
            raise Hold("This provider did not list an eligible explicit model ID for Hybrid.")
        return result

    @staticmethod
    def _expected(candidate: Grant, approved: Grant | None) -> str:
        return digest([candidate.stamp, approved.stamp if approved else None])

    def discover(self, host: str) -> list[dict[str, str]]:
        current = self._read()
        try:
            return [
                {**target.as_dict(), "mode": "tools", "expected": self._expected(grant, current.get(target))}
                for target, grant in self._candidates(host).items()
            ]
        except lm.LocalError as exc:
            raise Hold(str(exc)) from None

    def approve(self, host: str, model: str, *, expected: str, consent: bool) -> Grant:
        if consent is not True or not isinstance(expected, str) or not re.fullmatch(_SHA, expected):
            raise Hold("Refresh the provider and consent to a diagnostic tool exchange.")
        target = Target(host, model)
        previous = self._read().get(target)
        try:
            grant = self._candidates(host).get(target)
            if grant is None or self._expected(grant, previous) != expected:
                raise Hold(_CHANGED)
            if host in lm.PORTS:
                endpoint = lm.Target.configured(host)
                if grant.binding != f"127.0.0.1:{endpoint.port}":
                    raise Hold(_CHANGED)
                check = lm.check(endpoint, model, test_tools=True)
                if check.get("model") != model or check.get("tool_probe") is not True:
                    raise Hold("The diagnostic tool exchange did not complete.")
                if host == "ollama" and _ollama_ids(endpoint).get(model) != grant.identity:
                    raise Hold(_CHANGED)
            else:
                identity = _probe(self._cli(host, grant.binding), target)
                grant = _grant(target, grant.binding, identity)
        except lm.LocalError as exc:
            raise Hold(str(exc)) from None
        self._update(target, previous, grant)
        return grant

    def revoke(self, host: str, model: str) -> None:
        target = Target(host, model)
        current = self._read().get(target)
        if current:
            self._update(target, current, None)

    def catalog(self) -> Catalog:
        return Catalog(self._read().values())

    def workers(self, stop: lm.Stop | None = None) -> dict[str, Worker]:
        result: dict[str, Worker] = {}
        for grant in self._read().values():
            bind(result, grant, _Approved(self, grant, stop))
        return result

    def _folder(self) -> None:
        info = self.path.parent.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise Hold("The ARF home must be a directory, not a symbolic link or file.")
        if sys.platform == "win32":
            windows_access.require_private(self.path.parent)
        if sys.platform != "win32":
            if info.st_uid != os.geteuid():
                raise Hold(
                    "The ARF home directory belongs to another account. Check the account running ARF and ARF_HOME."
                )
            mode = stat.S_IMODE(info.st_mode)
            if mode & 0o022:
                raise Hold(
                    f"The ARF home directory allows group or other users to write (mode {mode:04o}). "
                    "Use an owner-controlled directory. Review ARF_HOME and the folder permissions. "
                    "Hybrid stopped before reading any approvals."
                )
            if mode & 0o700 != 0o700:
                raise Hold("The ARF home directory needs read, write and search access for its owner.")

    def _contents(self) -> bytes:
        # Check both the directory entry and the opened inode. Never follow
        # a provider link or consume data from a pipe or special device.
        entry = self.path.lstat()
        if not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1:
            raise Hold("routing-providers.json must be a regular file with no symbolic or hard links.")
        if sys.platform != "win32" and entry.st_uid != os.geteuid():
            raise Hold("routing-providers.json belongs to another account. Check which account runs ARF.")
        if sys.platform != "win32" and (entry.st_mode & 0o077 or not entry.st_mode & 0o400):
            raise Hold(
                f"routing-providers.json has mode {stat.S_IMODE(entry.st_mode):04o}. "
                "Review ownership and contents, then use owner-only permissions (0600)."
            )
        if entry.st_size > _LIMIT:
            raise Hold("routing-providers.json exceeds the 1 MiB limit. Check or restore a verified copy.")
        with open_evidence(self.path.parent, [self.path.name]) as fd:
            if sys.platform == "win32":
                windows_access.require_private(self.path)
            opened = os.fstat(fd)
            if (
                not os.path.samestat(entry, opened)
                or entry.st_mode != opened.st_mode
                or entry.st_uid != opened.st_uid
                or opened.st_nlink != 1
            ):
                raise Hold("routing-providers.json changed during access. Refresh the assignment.")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(_LIMIT + 1)
        if len(data) > _LIMIT:
            raise Hold("routing-providers.json exceeds the 1 MiB limit. Check or restore a verified copy.")
        return data

    def _read(self) -> dict[Target, Grant]:
        # Writers replace the whole file atomically. Readers need no lock or provider probes.
        try:
            self._folder()
        except FileNotFoundError:
            return {}
        except OSError:
            raise Hold(
                "Cannot inspect the ARF home directory. Check ARF_HOME and access permissions."
            ) from None
        try:
            raw = self._contents()
        except FileNotFoundError:
            return {}
        except OSError:
            raise Hold(
                "Cannot read routing-providers.json. Check owner access and the ARF home directory."
            ) from None
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
            if (
                not isinstance(data, dict)
                or set(data) != {"version", "grants"}
                or type(data["version"]) is not int
                or data["version"] != 1
                or not isinstance(data["grants"], list)
            ):
                raise Hold(_BAD_STORE)
            result = {}
            for row in data["grants"]:
                if not isinstance(row, dict) or set(row) != {"target", "binding", "identity"}:
                    raise Hold(_BAD_STORE)
                target = Target.parse(row["target"])
                if target in result:
                    raise Hold(_BAD_STORE)
                result[target] = _grant(target, row["binding"], row["identity"])
            return result
        except (Hold, ValueError, RecursionError):
            raise Hold(_BAD_STORE) from None

    def _update(self, target: Target, previous: Grant | None, grant: Grant | None) -> None:
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._folder()
            with file_updates(self.path.parent):
                current = self._read()
                if current.get(target) != previous:
                    raise Hold(_CHANGED)
                if grant is None:
                    current.pop(target, None)
                else:
                    current[target] = grant
                rows = [
                    {"target": g.target.as_dict(), "binding": g.binding, "identity": g.identity}
                    for g in current.values()
                ]
                text = json.dumps({"version": 1, "grants": rows}, indent=2) + "\n"
                if len(text) > _LIMIT:
                    raise Hold("Remove unused approvals before adding more providers.")
                _publish(self.path, text)
                if sys.platform == "win32":
                    windows_access.require_private(self.path)
        except OSError:
            raise Hold("Cannot save approved Hybrid providers. Check the ARF home directory.") from None
