"""A local protocol stand-in. Never invoke a real CLI or read account data."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import patch

from arf_kernel.routing import claude
from arf_kernel.routing.models import Hold, Outcome, Target, WorkRequest

_MODEL = "claude-sonnet-4-6"
_TOOL = {
    "name": "arf_command",
    "description": "One role-bound request",
    "inputSchema": {
        "type": "object",
        "required": ["args"],
        "properties": {"args": {"type": "array", "items": {"type": "string"}}},
    },
}
_STUB = r"""
import os,sys,json,time
from pathlib import Path
base=Path(__file__).parent
cfg=json.loads((base/'fixture.json').read_text())
mode=cfg.get("mode")
cwd=str(Path.cwd())
args=sys.argv[1:]
def emit(message):
    print(json.dumps(message))
def arg(key):
    return args[args.index(key)+1]
assert not ({"ANTHROPIC_API_KEY","ANTHROPIC_AUTH_TOKEN","ANTHROPIC_BASE_URL","CLAUDE_CODE_OAUTH_TOKEN","ARF_HOME","NODE_OPTIONS"} & os.environ.keys())
assert "--safe-mode" in args and "--restricted" in args and Path.cwd()!=base
plugins=Path(os.environ["CLAUDE_CODE_PLUGIN_CACHE_DIR"])
assert plugins==Path.cwd()/"plugins" and plugins.stat().st_mode & 0o777 == 0o700
assert os.environ["DISABLE_TELEMETRY"]=="1"
account="active"
if args[-2:]==["auth","status"]:
    if mode=="switch" and (base/"calls").exists():account="changed"
    if mode=="timeout":time.sleep(20)
    if mode=="error":
        print("private error input",file=sys.stderr)
        raise SystemExit(3)
    emit({"loggedIn":True,"authMethod":"api_key" if mode=="api" else "claude.ai","apiProvider":"firstParty",
          "subscriptionType":"team" if mode=="managed" else "max", "email":account+"@example.test"})
    raise SystemExit()
assert "--strict-mcp-config" in args and "--no-session-persistence" in args
assert arg("--tools")=="" and arg("--permission-mode")=="dontAsk" and arg("--permission-prompts")=="none"
assert json.loads(arg("--settings"))["disableAllHooks"] and not json.loads(arg("--mcp-config"))["mcpServers"]
settings=json.loads(arg("--settings"))
assert settings["syncClaudeAiPlugins"] is False and settings["syncClaudeAiSkills"] is False
assert settings["enabledPlugins"]["cc-plugin-agents-md@builtin"] is False
assert settings["enabledPlugins"]["cc-plugin-plugin-authoring@builtin"] is False
assert "--include-hook-events" in args and "--disable-slash-commands" in args
assert "sensitive request" not in str(args)
assert "role instructions" in Path(arg("--system-prompt-file")).read_text()
body=json.load(sys.stdin)
assert body["assignment"]=="sensitive request" and body["role"]=="research-team"
with (base/"calls").open("a") as f:
    f.write(cwd+"\n")
if mode=="malformed":
    print("private error input")
    raise SystemExit()
model=arg("--model")
from uuid import UUID
session=arg("--session-id")
assert UUID(session).version==4 and "--no-session-persistence" in args
with (base/"session-ids").open("a") as f:
    print(session,file=f)
init={"type":"system","subtype":"init","session_id":session,"cwd":cwd,"apiKeySource":"none","permissionMode":"dontAsk",
      "plugins":[],"mcp_servers":[],"skills":[],"model":model,"tools":["StructuredOutput"]}
if mode=="init":init["model"]="claude-mismatch"
if mode=="native":init["tools"].append("Write")
if mode=="plugin":init["plugins"].append({"name":"unknown"})
if mode.startswith("builtin"):
    init["plugins"]=[{"name":n,"path":"builtin","source":n+"@builtin"} for n in
                    ("cc-plugin-telemetry","cc-plugin-privacy","cc-plugin-agents-md","cc-plugin-plugin-authoring")]
    if mode=="builtin_mixed":init["plugins"].append({"name":"Private extension","path":"/private/path"})
    if mode=="builtin_native":init["tools"].append("Write")
    if mode=="builtin_skills":init["skills"].append("untrusted")
    if mode=="builtin_mcp":init["mcp_servers"].append({"name":"additional"})
    if mode=="builtin_error":init["plugin_errors"]=["untrusted"]
    if mode=="builtin_hook":emit({"type":"keep_alive","payload":"bad"})
    if mode=="builtin_heartbeat":emit({"type":"keep_alive"})
if mode=="mcp":init["mcp_servers"].append({"name":"sidecar"})
if mode=="credential":init["apiKeySource"]="ANTHROPIC_API_KEY"
if mode!="noinit": emit(init)
if mode=="builtin_heartbeat":emit({"type":"keep_alive"})
if mode=="builtin_hook_event":emit({"type":"system","session_id":session,"subtype":"hook_started"})
if mode=="hook":emit({"type":"system","session_id":session,"subtype":"hook_started"})
assistant={"type":"assistant","session_id":session,"message":{"model":model,"content":[{"type":"tool_use","name":"StructuredOutput"}]}}
if mode=="assistant":assistant["message"]["model"]="claude-mismatch"
if mode=="shell":assistant["message"]["content"][0]["name"]="Bash"
if mode=="child":assistant["parent_tool_use_id"]="nested"
emit(assistant)
action={"kind":"call","name":"arf_command","arguments":json.dumps({"args":["status"]}),"text":""}
if mode=="role":action["name"]="arf_assign_team"
if mode=="schema":action["arguments"]='{"args":true}'
if mode=="duplicate":action["arguments"]='{"args":["allow"],"args":["status"]}'
if mode=="answer" or (body["history"] and mode!="repeat"):
    if mode!="answer":
        assert body["history"][0]["result"]=="test checkpoint"
    action={"kind":"answer","name":"","arguments":"{}","text":"Summary"}
result={"type":"result","session_id":session,"subtype":"success","modelUsage":{model:{}},"structured_output":action,"is_error":False}
if mode=="missing":result.pop("modelUsage")
if mode=="mixed":result["modelUsage"]["other"]={}
if mode=="abort":result["terminal_reason"]="aborted_tools"
if mode=="missing_reply":result.pop("structured_output")
if mode=="foreign_session":result["session_id"]="other"
emit(result)
if mode=="second_result":emit(result)
"""


class ClaudeTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        mock = self.base / "stub"
        mock.write_text("#!" + sys.executable + "\n" + _STUB, encoding="utf-8")
        mock.chmod(0o700)
        self.worker = claude.ClaudeWorker(str(mock), timeout=4, max_steps=2)
        self.called: list[tuple[str, dict[str, Any]]] = []
        self.request = WorkRequest(
            Target("claude", _MODEL),
            "research-team",
            "role instructions",
            "sensitive request",
            (_TOOL,),
            self.broker,
            lambda: None,
        )
        self.marker = self.base / "calls"
        for p in (
            patch.object(claude, "_MANAGED", self.base),
            patch.dict(
                "os.environ",
                {
                    "ANTHROPIC_API_KEY": "masked",
                    "CLAUDE_CODE_OAUTH_TOKEN": "masked",
                    "NODE_OPTIONS": "masked",
                    "ARF_HOME": "masked",
                },
            ),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.mode("answer")
        binding = self.worker.discover_account()
        self.worker = claude.ClaudeWorker(str(mock), account_binding=binding, timeout=4, max_steps=2)

    def broker(self, name: str, args: dict[str, Any]) -> tuple[bool, str]:
        self.called.append((name, args))
        return True, "test checkpoint"

    def mode(self, value: str) -> None:
        (self.base / "fixture.json").write_text(json.dumps({"mode": value}), encoding="utf-8")

    def test_broker_round_trip_does_not_leak_native_access_or_reuse_cli_session(self) -> None:
        self.mode("exchange")
        reply = self.worker(self.request)
        self.assertEqual(reply, Outcome("Summary", _MODEL, "claude"))
        self.assertEqual(self.called, [("arf_command", {"args": ["status"]})])
        folders = self.marker.read_text().splitlines()
        self.assertEqual(len(set(folders)), 2)
        self.assertEqual(len(set((self.base / "session-ids").read_text().splitlines())), 2)
        self.assertFalse(any(Path(f).exists() for f in folders))

    def test_invalid_identity_protocol_or_capabilities_stop_before_action(self) -> None:
        for mode in (
            "init",
            "assistant",
            "mcp",
            "plugin",
            "builtin_mixed",
            "builtin_native",
            "builtin_skills",
            "builtin_mcp",
            "builtin_error",
            "builtin_hook",
            "builtin_hook_event",
            "native",
            "shell",
            "credential",
            "noinit",
            "hook",
            "child",
            "role",
            "schema",
            "duplicate",
            "missing",
            "mixed",
            "abort",
            "missing_reply",
            "foreign_session",
            "second_result",
            "malformed",
        ):
            with self.subTest(mode=mode):
                self.mode(mode)
                with self.assertRaises(claude.ClaudeWorkerError) as failure:
                    self.worker(self.request)
                self.assertNotIn("private error input", str(failure.exception))
                self.assertEqual(self.called, [])

    def test_known_builtin_inventory_and_empty_heartbeat_permit_only_broker_work(self) -> None:
        self.mode("builtin_heartbeat")
        self.assertEqual(self.worker(self.request), Outcome("Summary", _MODEL, "claude"))
        self.assertEqual(self.called, [("arf_command", {"args": ["status"]})])

    def test_plugin_names_cannot_substitute_for_a_builtin_descriptor(self) -> None:
        name = "cc-plugin-privacy"
        valid = {"name": name, "path": "builtin", "source": name + "@builtin"}
        claude._check_plugins([valid])
        bad: object
        for bad in (
            None,
            {},
            [name],
            [{"name": name}],
            [valid, valid],
            [{**valid, "path": "/private/path"}],
            [{**valid, "source": name + "@private"}],
            [{**valid, "hook": "private"}],
            [{"name": "cc-plugin-unreviewed", "path": "builtin", "source": "cc-plugin-unreviewed@builtin"}],
            [{"name": [], "path": "builtin", "source": "private"}],
        ):
            with self.subTest(bad=bad), self.assertRaises(claude.ClaudeWorkerError) as exc:
                claude._check_plugins(bad)
            self.assertNotIn("private", str(exc.exception))

    def test_probe_reads_only_a_fingerprint_and_does_not_grant_inference(self) -> None:
        probe = claude.ClaudeWorker(self.worker.executable)
        fingerprint = probe.discover_account()
        self.assertRegex(fingerprint, "^[0-9a-f]{64}$")
        self.assertEqual(fingerprint, self.worker.binding)
        with self.assertRaisesRegex(claude.ClaudeWorkerError, "approved Claude account"):
            probe(self.request)
        self.assertFalse(self.marker.exists())

    def test_no_model_call_with_unconfirmed_login_or_consent(self) -> None:
        for mode in ("api", "managed", "error"):
            self.mode(mode)
            with self.assertRaises(claude.ClaudeWorkerError) as failure:
                self.worker(self.request)
            self.assertNotIn("private error input", str(failure.exception))
        self.mode("answer")
        with self.assertRaises(claude.ClaudeWorkerError):
            claude.ClaudeWorker(self.worker.executable, account_binding="incorrect")(self.request)
        with self.assertRaises(claude.ClaudeWorkerError):
            self.worker(replace(self.request, target=Target("claude", "sonnet")))
        (self.base / "managed-settings.json").touch()
        with self.assertRaises(claude.ClaudeWorkerError):
            self.worker(self.request)
        self.assertFalse(self.marker.exists())

    def test_budget_holds_before_another_side_effect_or_account_change(self) -> None:
        for mode in ("switch", "repeat"):
            self.marker.unlink(missing_ok=True)
            self.called.clear()
            self.mode(mode)
            with self.assertRaises(claude.ClaudeWorkerError):
                self.worker(self.request)
            self.assertEqual(len(self.called), 1)

    def test_halt_before_broker_and_timeout(self) -> None:
        self.mode("exchange")

        def check() -> None:
            if self.marker.exists():
                raise Hold("Stopped by researcher")

        with self.assertRaisesRegex(Hold, "Stopped by researcher"):
            self.worker(replace(self.request, check=check))
        self.assertFalse(self.called)
        self.mode("timeout")
        with self.assertRaisesRegex(claude.ClaudeWorkerError, "timed out"):
            claude.ClaudeWorker(self.worker.executable, account_binding=self.worker.binding, timeout=0.15)(
                self.request
            )
