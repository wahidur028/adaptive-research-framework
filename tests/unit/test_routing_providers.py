"""Hybrid setup, persistence and dispatch. All endpoints and CLI identities are test doubles."""

from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from test_016_local import OLLAMA, VLLM, Local, call
from test_016_local import local as fake_provider

from arf_kernel import assistants
from arf_kernel import local_models as lm
from arf_kernel.routing import claude
from arf_kernel.routing.codex import CodexWorker
from arf_kernel.routing.models import Hold, Outcome, Target, Unavailable, WorkRequest
from arf_kernel.routing.policy import Grant
from arf_kernel.routing_providers import Providers

provider = fake_provider
Json = dict[str, Any]
_TOOL = {
    "name": "arf_command",
    "description": "Role-bound command",
    "inputSchema": {
        "type": "object",
        "required": ["args"],
        "properties": {"args": {"type": "array", "items": {"type": "string"}}},
    },
}


def no_cli(host: str) -> str:
    pytest.fail(f"Unexpected CLI launch for {host}")


def setup() -> Providers:
    return Providers(assistants.Catalogs(no_cli))


def approve(providers: Providers, host: str = "ollama") -> Grant:
    item = providers.discover(host)[0]
    return providers.approve(host, item["model"], expected=item["expected"], consent=True)


def request_for(grant: Grant, broker: Any = None) -> WorkRequest:
    def reject(name: str, args: Json) -> tuple[bool, str]:
        pytest.fail(f"Unexpected tool call {name}")

    return WorkRequest(
        grant.target, "coding-team", "Role rules", "Private task", (_TOOL,), broker or reject, lambda: None
    )


@pytest.mark.parametrize("host,model", [("ollama", OLLAMA), ("vllm", VLLM)])
def test_explicit_enrollment_restart_and_real_tool_loop(
    host: str, model: str, provider: Local, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARF_VLLM_API_KEY", "private-key")
    lm.protect_key()
    service = setup()
    original = assistants.selected()
    assert not service.catalog().inventory() and not service.workers() and not provider.calls
    (item,) = service.discover(host)
    assert item["model"] == model and set(item) == {"host", "model", "mode", "expected"}
    assert not any(data for _, _, data in provider.calls)
    with pytest.raises(Hold):
        service.approve(host, model, expected=item["expected"], consent=False)
    with pytest.raises(Hold):
        service.approve(host, model, expected="0" * 64, consent=True)
    assert not any(data for _, _, data in provider.calls)
    provider.fail_probe = True
    with pytest.raises(Hold):
        service.approve(host, model, expected=item["expected"], consent=True)
    assert not service.path.exists()
    provider.fail_probe = False
    grant = service.approve(host, model, expected=item["expected"], consent=True)
    assert grant.target == Target(host, model) and assistants.selected() == original
    assert "private-key" not in service.path.read_text() and not service.path.stat().st_mode & 0o077
    assert not provider.turns
    count = len(provider.calls)
    restored = setup()
    assert restored.catalog().inventory() == [{"host": host, "model": model, "mode": "tools"}]
    worker = restored.workers()[grant.stamp]
    assert len(provider.calls) == count
    log = []

    def broker(name: str, args: Json) -> tuple[bool, str]:
        log.append((name, args))
        return True, "Returned result"

    provider.answers = [call("arf_command", args=["status"]), "<think>Withheld</think>Final answer"]
    assert worker(request_for(grant, broker)) == Outcome("Final answer", model, host)
    assert log == [("arf_command", {"args": ["status"]})]
    assert len(provider.turns) == 2 and "Returned result" in str(provider.turns[-1])
    assert all(auth == ("Bearer private-key" if host == "vllm" else "") for _, auth, _ in provider.calls)
    if host == "vllm":
        assert all(packet["parallel_tool_calls"] is False for packet in provider.turns)
    count = len(provider.calls)
    service.revoke(host, model)
    with pytest.raises(Hold):
        worker(request_for(grant))
    assert len(provider.calls) == count and not restored.catalog().inventory()


def test_stop_port_remote_and_reported_identity_are_holds(
    provider: Local, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = setup()
    grant = approve(service)
    stop = lm.Stop()
    stop.cancel()
    with pytest.raises(Hold, match="cancelled"):
        service.workers(stop)[grant.stamp](request_for(grant))
    worker = service.workers()[grant.stamp]
    with monkeypatch.context() as patch:
        patch.setenv("ARF_OLLAMA_PORT", str(provider.port % 65535 + 1))
        with pytest.raises(Hold, match="changed"):
            worker(request_for(grant))
    provider.remote = True
    with pytest.raises(Hold, match="another service"):
        worker(request_for(grant))
    assert not provider.turns
    provider.remote = False
    provider.alias = "wrong-model"
    provider.answers.append(call("arf_command", args=["status"]))
    with pytest.raises(Hold) as error:
        worker(request_for(grant))
    assert not isinstance(error.value, Unavailable)


def test_ollama_digest_blocks_retag_and_reviewer_aliases(
    provider: Local, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = provider.answer
    digest = "a" * 64

    def inventory(route: str, data: Json) -> Json:
        if route == "/api/tags":
            return {"models": [{"name": n, "digest": digest} for n in (OLLAMA, "alias", "embed-text")]}
        return answer(route, data)

    monkeypatch.setattr(provider, "answer", inventory)
    service = setup()
    items = service.discover("ollama")
    assert {item["model"] for item in items} == {OLLAMA, "alias"}
    first, second = [
        service.approve("ollama", i["model"], expected=i["expected"], consent=True) for i in items
    ]
    assert first.fingerprints & second.fingerprints
    digest = "b" * 64
    with pytest.raises(Hold, match="changed"):
        service.workers()[first.stamp](request_for(first))
    assert not provider.turns


def test_only_explicit_availability_is_retryable_before_tools(provider: Local) -> None:
    service = setup()
    grant = approve(service)
    worker = service.workers()[grant.stamp]
    for code in (429, 503, 400, 401, 403, 500, 302):
        provider.status = code
        with pytest.raises(Hold) as error:
            worker(request_for(grant))
        assert isinstance(error.value, Unavailable) == (code in (429, 503))
        assert "sensitive error" not in str(error.value)
    provider.status = 200
    provider.answers = [call("arf_command", args=["status"])]

    def broker(name: str, args: Json) -> tuple[bool, str]:
        provider.status = 429
        return True, "done"

    with pytest.raises(Hold, match="after a tool") as error:
        worker(request_for(grant, broker))
    assert not isinstance(error.value, Unavailable)


def test_revoke_while_listing_models_prevents_dispatch(
    provider: Local, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = setup()
    grant = approve(service)
    answer = provider.answer

    def revoke(route: str, data: Json) -> Json:
        if route == "/api/show":
            setup().revoke("ollama", OLLAMA)
        return answer(route, data)

    monkeypatch.setattr(provider, "answer", revoke)
    with pytest.raises(Hold, match="changed"):
        service.workers()[grant.stamp](request_for(grant))
    assert not provider.turns


def test_parallel_approvals_merge_and_stale_consent_cannot_overwrite(provider: Local) -> None:
    service = setup()
    stale = service.discover("ollama")[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda host: approve(setup(), host), ["ollama", "vllm"]))
    assert set(service.workers()) == {g.stamp for g in results}
    with pytest.raises(Hold, match="changed"):
        service.approve("ollama", OLLAMA, expected=stale["expected"], consent=True)


def test_snapshot_rejects_unsafe_storage_and_incomplete_data(tmp_path: Path) -> None:
    directory = tmp_path / "app"
    directory.mkdir(mode=0o700)
    path = directory / "routing-providers.json"
    service = Providers(assistants.Catalogs(no_cli), path)
    path.symlink_to(directory / "missing")
    with pytest.raises(Hold):
        service.catalog()
    path.unlink()
    path.write_text('{"version":1,"grants":[]}')
    path.chmod(0o644)
    with pytest.raises(Hold):
        service.catalog()
    path.chmod(0o600)
    assert not service.workers()
    path.write_text('{"version":1,"grants":[null]}')
    with pytest.raises(Hold):
        service.catalog()
    path.write_text('{"version":1,"grants":[null],"grants":[]}')
    with pytest.raises(Hold):
        service.catalog()
    path.unlink()
    directory.chmod(0o777)
    with pytest.raises(Hold):
        service.catalog()


def test_codex_requires_account_binding_tool_evidence_and_exact_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def which(host: str) -> str:
        assert host == "codex"
        return "test-codex"

    monkeypatch.setattr(assistants, "_codex_catalog", lambda program: ([["codex-test", "Test"]], ""))
    current = "codex:" + "a" * 64
    monkeypatch.setattr(CodexWorker, "discover_account", lambda self: current)
    calls: list[str] = []
    behavior = "no_call"

    def invoke(self: CodexWorker, request: WorkRequest) -> Outcome:
        if current != self.binding:
            raise Hold("Account changed.")
        calls.append(request.prompt)
        reply = "Done"
        if "echo_check" in request.prompt and behavior != "no_call":
            challenge = re.search(r"with value ([a-f0-9]+)", request.prompt)
            assert challenge
            _, reply = request.call("echo_check", {"value": challenge[1]})
            if behavior == "input":
                reply = challenge[1]
            if behavior == "mismatch":
                return Outcome(reply, "unrequested", "codex")
            if behavior == "repeat":
                request.call("echo_check", {"value": challenge[1]})
        return Outcome(reply, request.target.model, "codex")

    monkeypatch.setattr(CodexWorker, "__call__", invoke)
    service = Providers(assistants.Catalogs(which))
    (item,) = service.discover("codex")
    assert not calls and current not in str(item)
    current = "codex:" + "b" * 64
    with pytest.raises(Hold, match="changed"):
        service.approve("codex", item["model"], expected=item["expected"], consent=True)
    assert not calls
    for case, reason in [
        ("no_call", "answered without calling echo_check"),
        ("input", "omitted its exact receipt"),
        ("mismatch", "selected provider and model"),
        ("repeat", "expected diagnostic tool call"),
    ]:
        behavior = case
        with pytest.raises(Hold, match=reason):
            approve(service, "codex")
        assert not service.workers()
    behavior = "good"
    grant = approve(service, "codex")
    worker = service.workers()[grant.stamp]
    assert worker(request_for(grant)) == Outcome("Done", "codex-test", "codex")
    current = "codex:" + "c" * 64
    with pytest.raises(Hold, match="Account changed"):
        worker(request_for(grant))
    assert calls.count("Private task") == 1


_CLAUDE = r"""
import json, re, sys
from pathlib import Path
args = sys.argv[1:]
root = Path(__file__).parent
mode = (root / "mode").read_text()
def emit(**event):
    print(json.dumps(event))
if args[-2:] == ["auth", "status"]:
    emit(loggedIn=True, authMethod="claude.ai", apiProvider="firstParty", subscriptionType="pro",
         email=mode+"@private.test" if mode == "switched" else "active@private.test")
    sys.exit()
if "--input-format" in args:
    names = ["sonnet", "opus", "haiku", "claude-fable-5"] if mode.startswith("builtin_test") else ["sonnet"]
    emit(response={"request_id":"arf-models", "response":{"models":[{"value":v} for v in names]}})
    sys.exit()
selected = args[args.index("--model")+1]
session = args[args.index("--session-id")+1]
body = json.load(sys.stdin)
with (root/"sent").open("a") as out:
    out.write(selected+"\n")
model = "claude-sonnet-4-6" if selected=="sonnet" else selected
if mode.startswith("builtin_test"):
    model = {"haiku":"claude-haiku-4-5","opus":"claude-opus-4-6"}.get(selected,model)
    assert args[args.index("--tools")+1]==""
    if "echo_check" in body["assignment"]:
        role = Path(args[args.index("--system-prompt-file")+1]).read_text()
        assert "Call echo_check once" not in body["assignment"] and "real echo_check call" not in role
        assert "StructuredOutput" in role and "Never invoke their names as native tools" in role
        if body["history"]:
            assert "history[0].result" in role and "Do not repeat" in role
            assert body["history"][0]["result"] not in role and len(body["history"])==1
        else:
            assert 'name "echo_check"' in role
if mode == "different":
    model="claude-opus-4-6"
init = dict(type="system", subtype="init", session_id=session, cwd=str(Path.cwd()), apiKeySource="none",
            permissionMode="dontAsk", model=model, tools=["StructuredOutput"], plugins=[], mcp_servers=[], skills=[])
if mode.startswith("builtin"):
    sid = "foreign-private-id" if mode=="builtin_wrong" and body["history"] else session
    emit(type="system",subtype="ui_invalidate",session_id=sid,uuid="redraw",event="ui.render",
         written_at="2026-12-13T00:21:00Z")
    init["plugins"]=[{"name":n,"source":n+"@builtin","path":"builtin"}
                     for n in ("cc-plugin-privacy", "cc-plugin-telemetry", "cc-plugin-verbs")]
    if mode=="builtin_mixed" and body["history"]:
        init["plugins"].append({"name":"private","path":"/private/location","source":"private@marketplace"})
if mode.startswith("ordered"):
    for step in ("queued", "started"):
        emit(type="command_lifecycle", state=step, command_uuid="input", uuid=step,
             written_at="2026-12-10T10:23:56Z", session_id=session)
emit(**init)
if mode.startswith("ordered"):
    emit(type="system", subtype="commands_changed", commands=[], session_id=session, uuid="commands")
    emit(type="system", subtype="thinking_tokens", estimated_tokens=20, estimated_tokens_delta=20,
         user_message_uuid="input", uuid="tick", session_id=session)
if mode in ("quota","permission","other"):
    if mode!="other":
        emit(type="rate_limit_event", session_id=session, rate_limit_info={"status":"rejected"})
    emit(type="result", session_id=session, subtype="error_during_execution", is_error=True,
         permission_denials=["unapproved"] if mode=="permission" else [], result="rate_limit_error")
    sys.exit(1)
if "echo_check" in body["assignment"] and not body["history"]:
    value = re.search("with value ([a-f0-9]+)",body["assignment"])[1]
    action = dict(kind="call",name="echo_check",arguments=json.dumps({"value":value}),text="")
else:
    answer = body["history"][0]["result"] if body["history"] else "done"
    if mode == "conversation" and not body["history"]:
        answer = "Reused exchange." if "First response token." in body["assignment"] else "First response token."
    action = dict(kind="answer",name="",arguments="{}",text=answer)
if mode.startswith("builtin"):
    if mode=="builtin_test_direct" and not body["history"]:
        emit(type="assistant",session_id=session, message={"model":model,"content":[
             {"type":"tool_use","caller":{"type":"direct"},"name":"echo_check","id":"native",
              "input":json.loads(action["arguments"])}]})
        emit(type="user",session_id=session, message={"role":"user","content":[
             {"type":"tool_result","tool_use_id":"native","content":"private tool result"}]})
        emit(type="rate_limit_event",session_id=session,rate_limit_info={"status":"allowed"})
        for tokens in (10,20):
            emit(type="system",subtype="thinking_tokens",session_id=session,uuid="tick",
                 estimated_tokens=tokens,estimated_tokens_delta=10)
    if mode.startswith("builtin_test"):
        block = ({"type":"thinking","thinking":"private","signature":"hidden"}
                 if body["history"] or mode=="builtin_test_direct" else {"type":"text","text":"private"})
        emit(type="assistant",session_id=session,message={"model":model,"content":[block]})
        if mode.startswith("builtin_test_notice") and body["history"]:
            emit(type="system",subtype="informational",uuid="private-uuid",session_id=session,
                 level="notice",content=answer,prevent_continuation=mode=="builtin_test_notice_stop")
            if mode=="builtin_test_notice_only":
                action["text"]="No receipt."
    emit(type="assistant",session_id=session, message={"model":model,"content":[
         {"type":"tool_use","name":"StructuredOutput","id":"reply","input":action,"caller":{"type":"direct"}}]})
    emit(type="user",session_id=session, message={"role":"user","content":[
         {"type":"tool_result","tool_use_id":"reply","content":"ok"}]})
    if mode!="builtin_test_direct":
        emit(type="rate_limit_event",session_id=session,rate_limit_info={"status":"allowed"})
else:
    emit(type="assistant",session_id=session, message={"model":model,"content":[{"type":"text"}]})
emit(type="result", session_id=session,subtype="success", is_error=False,modelUsage={model:{}},
     terminal_reason="completed", structured_output=action)
if mode.startswith("ordered"):
    emit(type="command_lifecycle", state="completed", command_uuid="input", uuid="end",
         session_id="foreign-private-id" if mode=="ordered_wrong" and body["history"] else session)
"""


def test_claude_approval_requires_the_broker_even_if_the_cli_reports_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = tmp_path / "test-claude"
    binary.write_text("#!" + sys.executable + "\n" + _CLAUDE)
    binary.chmod(0o700)
    mode = tmp_path / "mode"
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    service = Providers(assistants.Catalogs(lambda host: str(binary) if host == "claude" else None))

    def check(model: str, variation: str = "") -> Grant:
        mode.write_text("builtin_test" + variation)
        item = next(row for row in service.discover("claude") if row["model"] == model)
        return service.approve("claude", model, expected=item["expected"], consent=True)

    check("sonnet")
    check("opus")
    assert check("claude-fable-5").expected_model == "claude-fable-5"
    assert len(service.workers()) == 3
    prior = service.path.read_bytes()
    for model, variation, reason in (
        ("claude-fable-5", "_notice_stop", r"Request 2.*event 4.*blocking"),
        ("claude-fable-5", "_notice_only", "omitted its exact receipt"),
        ("haiku", "_direct", r"Request 1.*event 3.*echo_check directly"),
    ):
        with pytest.raises(Hold, match=reason) as error:
            check(model, variation)
        assert "private" not in str(error.value)
        assert service.path.read_bytes() == prior
    assert (tmp_path / "sent").read_text().splitlines()[-1] == "haiku"
    assert check("claude-fable-5", "_notice").expected_model == "claude-fable-5"
    assert len(service.workers()) == 3
    grant = check("haiku")
    assert grant.expected_model == "claude-haiku-4-5"
    assert (tmp_path / "sent").read_text().splitlines()[-2:] == ["haiku", grant.expected_model]
    assert len(service.workers()) == 4
    assert service.workers()[grant.stamp](request_for(grant)).reported_model == grant.expected_model


def test_claude_checks_the_complete_session_before_granting_or_replacing_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = tmp_path / "test-claude"
    binary.write_text("#!" + sys.executable + "\n" + _CLAUDE)
    binary.chmod(0o700)
    mode = tmp_path / "mode"
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    service = Providers(assistants.Catalogs(lambda host: str(binary) if host == "claude" else None))
    mode.write_text("ordered_wrong")
    with pytest.raises(Hold, match=r"Request 2.*command_lifecycle.*different session ID") as error:
        approve(service, "claude")
    assert not service.path.exists()
    assert "foreign-private-id" not in str(error.value)
    mode.write_text("ordered")
    grant = approve(service, "claude")
    assert service.workers()[grant.stamp](request_for(grant)).text == "done"
    prior = service.path.read_bytes()
    mode.write_text("ordered_wrong")
    with pytest.raises(Hold, match="different session ID"):
        approve(service, "claude")
    assert service.path.read_bytes() == prior


def test_claude_plugin_filter_applies_to_both_approval_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = tmp_path / "test-claude"
    binary.write_text("#!" + sys.executable + "\n" + _CLAUDE)
    binary.chmod(0o700)
    mode = tmp_path / "mode"
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    service = Providers(assistants.Catalogs(lambda host: str(binary) if host == "claude" else None))
    mode.write_text("builtin_wrong")
    with pytest.raises(Hold, match=r"Request 2.*system/ui_invalidate.*different session ID"):
        approve(service, "claude")
    assert not service.path.exists()
    mode.write_text("builtin_mixed")
    with pytest.raises(Hold, match="external") as problem:
        approve(service, "claude")
    assert "private" not in str(problem.value)
    assert not service.workers()
    mode.write_text("builtin")
    grant = approve(service, "claude")
    assert grant.expected_model == "claude-sonnet-4-6"
    assert service.workers()[grant.stamp](request_for(grant)).reported_model == "claude-sonnet-4-6"


def test_claude_probe_resolves_alias_once_and_only_structured_quota_can_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = tmp_path / "test-claude"
    binary.write_text("#!" + sys.executable + "\n" + _CLAUDE)
    binary.chmod(0o700)
    mode = tmp_path / "mode"
    mode.write_text("different")
    monkeypatch.setattr(claude, "_MANAGED", tmp_path)
    service = Providers(assistants.Catalogs(lambda host: str(binary) if host == "claude" else None))
    with pytest.raises(Hold):
        approve(service, "claude")
    assert not service.catalog().inventory()
    mode.write_text("normal")
    grant = approve(service, "claude")
    assert grant.target.model == "sonnet" and grant.expected_model == "claude-sonnet-4-6"
    assert "private.test" not in service.path.read_text()
    worker = service.workers()[grant.stamp]
    assert worker(request_for(grant)) == Outcome("done", "claude-sonnet-4-6", "claude")
    sent = tmp_path / "sent"
    assert sent.read_text().splitlines()[-3:] == ["sonnet", "claude-sonnet-4-6", "claude-sonnet-4-6"]
    for status in ("quota", "permission", "different", "other"):
        mode.write_text(status)
        with pytest.raises(Hold) as error:
            worker(request_for(grant))
        assert isinstance(error.value, Unavailable) == (status == "quota")
    previous = sent.read_text()
    mode.write_text("switched")
    with pytest.raises(Hold, match="account changed"):
        worker(request_for(grant))
    assert previous == sent.read_text()
