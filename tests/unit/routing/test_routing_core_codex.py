"""Exercise a disposable Codex app-server stand-in. No user settings, model or login needed."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from arf_kernel.routing.codex import CodexWorker
from arf_kernel.routing.models import Hold, Outcome, Target, WorkRequest

# The transport runs this as an independent process on the real stdio boundary.
_STUB = r"""
import json, os, sys, time
from pathlib import Path
base=Path(__file__).parent
case=Path(__file__).name
flags=sys.argv[3:]
assert sys.argv[1:3]==['app-server','--stdio']
assert 'OPENAI_API_KEY' not in os.environ and 'CODEX_API_KEY' not in os.environ
assert 'ARF_HOME' not in os.environ
assert 'approval_policy="never"' in flags and 'features.shell_tool=false' in flags
assert 'features.hooks=false' in flags and 'features.apps=false' in flags
assert 'features.code_mode={enabled=false,direct_only_tool_namespaces=["arf"]}' in flags
assert 'features.code_mode=false' not in flags
assert 'features.code_mode_only_strict_3p_tools=false' in flags
assert 'features.code_mode_host={enabled=false,disable_in_process_fallback=true}' in flags
assert 'features.multi_agent_v2={enabled=false,disable_native_tools=true}' in flags
assert 'features.code_mode_only=false' in flags and 'features.sleep_tool=false' in flags
assert 'tools.experimental_request_user_input.enabled=false' in flags
assert not list(Path.cwd().iterdir()) and Path.cwd()!=base
(base/'cwd').write_text(os.getcwd())
def emit(**packet):
    print(json.dumps(packet),flush=True)
def read():
    line=sys.stdin.readline()
    if not line:sys.exit(0)
    return json.loads(line)
def done(**params):emit(id=f['id'],result=params)
state={'threadId':'thread-a','turnId':'turn-a'}
def item(kind, **data):
    emit(method='item/completed',params={**state,'item':{'type':kind,**data}})
count=0
while True:
    f=read()
    method=f['method']
    p=f['params']
    with (base/'events').open('a') as log: print(method,file=log)
    if case=='timeout':time.sleep(5)
    if method=='initialize':
        assert p['capabilities']['experimentalApi'] is True
        if case=='error':emit(id=f['id'],error={'code':1,'message':'private error'});continue
        if case=='garbage':print('garbage',flush=True);continue
        done(userAgent='sim')
    elif method=='initialized':continue
    elif method=='config/read':
        config={'model_provider':'openai','web_search':'disabled','mcp_servers':{},'notify':[]}
        if case=='custom':config['openai_base_url']='custom'
        done(config=config)
    elif method=='experimentalFeature/list':
        done(data=[{'name':a[9:].split('=')[0],'enabled':case=='shell' and 'shell_tool' in a} for a in flags if a.startswith("features.")])
    elif method=='account/read':
        assert not p['refreshToken']
        count+=1
        done(account={'type':'apiKey' if case=='apikey' else 'chatgpt','email':'private@example.test'},
             requiresOpenaiAuth=True, userId='other' if case=='changed' and count==2 else 'researcher')
    elif method=='thread/start':
        assert p['cwd']==os.getcwd() and p['sandbox']=='read-only' and p['approvalPolicy']=='never'
        assert p['ephemeral'] and p['environments']==[] and p['runtimeWorkspaceRoots']==[]
        assert not p['allowProviderModelFallback'] and p['developerInstructions'].startswith('role instructions')
        assert p['modelProvider']=='openai' and p['model']=='test-model'
        if case=='panel':
            assert p['dynamicTools']==[] and p['developerInstructions']=='role instructions'
        else:
            assert 'arf namespace' in p['developerInstructions']
            namespace,=p['dynamicTools']
            assert namespace['name']=='arf' and namespace['type']=='namespace'
            tool,=namespace['tools']
            assert tool['name']=='arf_command' and tool['type']=='function'
            assert tool['deferLoading'] is False and tool['inputSchema']['required']==['args']
        settings={'model':'other' if case=='reroute-start' else 'test-model','modelProvider':'openai'}
        thread={'id':'thread-a', 'ephemeral':True, **settings}
        if case!='old':thread['environments']=['some'] if case=='environment' else []
        done(**settings,thread=thread,runtimeWorkspaceRoots=[],instructionSources=[],cwd=os.getcwd(),
             approvalPolicy='never',sandbox={'type':'readOnly','networkAccess':case=='network'})
        emit(method='thread/started',params={'thread':thread})
    elif method=='mcpServerStatus/list':done(data=['extra'] if case=='mcp' else [])
    elif method=='turn/start':
        assert p['threadId']=='thread-a' and p['environments']==[] and p['model']=='test-model'
        assert p["input"]==[{"type":"text","text":"private prompt"}]
        done(turn={'id':'turn-a','status':'inProgress'})
        if case=='notify':emit(method='turn/started',params={'turn':{'model':'other'}})
        if case=='reroute':emit(method='model/rerouted',params={**state,'toModel':'other'})
        if case=='settings':emit(method='thread/settings/updated',params={'threadId':'thread-a','threadSettings':{'model':'other'}})
        if case=='approval':
            emit(method='item/fileChange/requestApproval',id=77,params=state)
            reply=read()
            if 'error' in reply and reply['id']==77:(base/'refused').touch()
            break
        if case=='native':item('commandExecution')
        if case=='thread':state['threadId']='wrong'
        if case=='turn':state['turnId']='wrong'
        if case=='panel':
            item('agentMessage',phase='final_answer',text='Blind opinion')
            emit(method='turn/completed',params={'threadId':'thread-a','turn':{'id':'turn-a','status':'completed'}})
            break
        params={**state,'namespace':'arf','tool':'arf_command','callId':'1','arguments':{'args':['status']}}
        if case=='name':params['tool']='arf_write_file'
        if case=='args':params['arguments']['privateFlag']=True
        if case=='namespace':params['namespace']='untrusted'
        if case=='unnamed':del params['namespace']
        if case=='null_namespace':params['namespace']=None
        emit(method='item/tool/call',id=90,params=params)
        assert read()=={'id':90,'result':{'success':True,'contentItems':[{'type':'inputText','text':'role result'}]}}
        if case in ('duplicate','budget'):
            if case=='budget':params['callId']='2'
            emit(method='item/tool/call',id=91,params=params)
            break
        item('agentMessage',phase='commentary',text='Preparing a result')
        if case!='empty':item('agentMessage',phase='final_answer',text='Verified report')
        emit(method='turn/completed',params={'threadId':'thread-a','turn':{'id':'turn-a','status':'failed' if case=='partial' else 'completed'}})
        break
    else:raise AssertionError()
"""


class TestCodexWorker(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.calls: list[str] = []
        self.env = patch.dict(
            os.environ,
            {
                "CODEX_API_KEY": "must-not-leak",
                "OPENAI_API_KEY": "must-not-leak",
                "ARF_HOME": "must-not-leak",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.binding = self.worker("probe").discover_account()
        self.request = WorkRequest(
            Target("codex", "test-model"),
            "research-team",
            "role instructions",
            "private prompt",
            (
                {
                    "name": "arf_command",
                    "description": "Run a role-bound ARF command",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"args": {"type": "array", "items": {"type": "string"}}},
                        "required": ["args"],
                        "additionalProperties": False,
                    },
                },
            ),
            self.call,
            lambda: None,
        )

    def call(self, name: str, args: dict[str, object]) -> tuple[bool, str]:
        self.calls.append(name)
        self.assertEqual(args, {"args": ["status"]})
        return True, "role result"

    def worker(self, case: str, timeout: float = 8) -> CodexWorker:
        p = self.root / case
        p.write_text(f"#!{sys.executable}\n" + _STUB)
        p.chmod(0o700)
        (self.root / "events").unlink(missing_ok=True)
        return CodexWorker(str(p), account_binding=getattr(self, "binding", ""), timeout=timeout, max_calls=1)

    def test_subscribed_model_and_broker(self) -> None:
        self.assertFalse("researcher" in self.binding or "@" in self.binding)
        self.assertNotIn("turn/start", (self.root / "events").read_text())
        result = self.worker("good")(self.request)
        self.assertEqual(result, Outcome("Verified report", "test-model", "codex"))
        self.assertEqual(self.calls, ["arf_command"])
        self.assertFalse(Path((self.root / "cwd").read_text()).exists())

    def test_blind_panel_does_not_receive_a_tool_namespace(self) -> None:
        request = replace(self.request, tools=(), role="evidence-verifier")
        self.assertEqual(self.worker("panel")(request).text, "Blind opinion")
        self.assertEqual(self.calls, [])

    def test_refuse_before_sharing_prompt(self) -> None:
        for case in (
            "apikey",
            "changed",
            "custom",
            "shell",
            "old",
            "mcp",
            "network",
            "environment",
            "reroute-start",
            "error",
            "garbage",
        ):
            with self.subTest(case=case), self.assertRaises(Hold) as error:
                self.worker(case)(self.request)
            self.assertNotIn("private", str(error.exception))
            self.assertNotIn("turn/start", (self.root / "events").read_text())
        self.assertEqual(self.calls, [])

    def test_fail_closed_before_broker_call(self) -> None:
        for case in (
            "thread",
            "turn",
            "reroute",
            "notify",
            "settings",
            "native",
            "name",
            "args",
            "namespace",
            "unnamed",
            "null_namespace",
            "approval",
        ):
            with self.subTest(case=case), self.assertRaises(Hold):
                self.worker(case)(self.request)
            self.assertEqual(self.calls, [])
        self.assertTrue((self.root / "refused").exists())

    def test_incomplete_or_duplicate_work_never_retried(self) -> None:
        for case in ("empty", "partial", "duplicate", "budget"):
            self.calls.clear()
            with self.subTest(case=case), self.assertRaises(Hold):
                self.worker(case)(self.request)
            self.assertEqual(self.calls, ["arf_command"])
            self.assertEqual((self.root / "events").read_text().count("turn/start"), 1)

    def test_state_change_after_tool_stops_turn(self) -> None:
        def check() -> None:
            if self.calls:
                raise Hold("paused")

        with self.assertRaisesRegex(Hold, "paused"):
            self.worker("pause")(replace(self.request, check=check))
        self.assertEqual(self.calls, ["arf_command"])

    def test_timeout_and_unauthorized_target(self) -> None:
        with self.assertRaisesRegex(Hold, "responding"):
            self.worker("timeout", timeout=0.15)(self.request)
        with self.assertRaises(Hold):
            self.worker("bad-host")(replace(self.request, target=Target("vllm", "test-model")))
        with self.assertRaises(Hold):
            CodexWorker()(self.request)
        self.assertEqual(self.calls, [])
