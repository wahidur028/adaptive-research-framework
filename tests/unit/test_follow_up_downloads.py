"""Final study follow-up and saved-output checks using a stand-in host."""

from __future__ import annotations

import http.cookiejar
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

from arf_kernel import claims, exposure, home, sessions, web
from arf_kernel.kernel import Kernel

ROOT = Path(__file__).resolve().parents[2]
LEAD = "research-lead"
RUNNER = "experiment-team"


def study(root: Path) -> tuple[Kernel, str]:
    root.mkdir()
    kernel = Kernel.create(root, "Study follow-up")
    kernel.brief_propose(LEAD, {"goal": "Test review and delivery"})
    kernel.brief_confirm(1)
    kernel.budget_set(4, "runs")
    job = ""
    documents = {**claims.TEMPLATES, "exposure-score": json.dumps(exposure.template())}
    for stage in kernel.state().stages:
        for kind in stage["artifacts"]:
            name = "Research report résumé.md" if kind == "report" else f"{kind}.md"
            (root / name).write_text(documents.get(kind, f"Saved {kind}."), encoding="utf-8")
            kernel.artifact_register("research-team", kind, name)
        for clause, verdict in (("report", "report"), ("accept", "accept")):
            for role in stage[clause]:
                ticket = kernel.review_request(LEAD, stage["id"], role)
                kernel.review_submit(role, ticket, verdict, "Fixture")
        kernel.gate_pass(LEAD, stage["id"])
        if stage["id"] == 3:
            job = kernel.job_reserve(RUNNER, 1, "true", expect="a test result", experiment="E01")
            kernel.job_allow(job)
            kernel.job_dispatch(RUNNER, job)
    home.remember(root)
    return kernel, job


class FollowUpDownloadsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp, "study").resolve()
        self.enterContext(
            patch.dict(
                "os.environ",
                {
                    "ARF_HOME": str(Path(tmp, "home")),
                    "FAKE_ARF": str(ROOT / "plugin" / "bin" / "arf"),
                    "FAKE_CLAUDE": "good",
                    "FAKE_SLEEP": "0",
                },
            )
        )
        self.kernel, self.job = study(self.root)
        self.path = str(self.root)
        self.server, self.app = web.make_server(0, claude=str(ROOT / "tests" / "fakes" / "claude"))
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.worker.join, 5)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.app.port}"
        self.client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        with self.client.open(self.url + "/login?key=" + self.app.login_key(), timeout=5):
            pass

    def download(self, source: str, name: str = "") -> str:
        return self.url + "/api/download?" + urlencode({"path": self.path, "source": source, "name": name})

    def send(self, text: str) -> dict[str, Any]:
        settings = {"Origin": self.url, "Content-Type": "application/json"}
        data = json.dumps({"path": self.path, "text": text}).encode()
        with self.client.open(Request(self.url + "/api/chat/send", data, settings), timeout=5) as response:
            result: dict[str, Any] = json.load(response)
            return result

    def await_reply(self) -> dict[str, Any]:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            chat = self.app.chats.read(self.path, 0)
            if not chat["busy"]:
                last: dict[str, Any] = chat["entries"][-1]
                return last
            time.sleep(0.02)
        self.fail("The stand-in lead did not respond")

    def test_completed_study_accepts_follow_up_and_resumes_host_conversation(self) -> None:
        command = sessions.command
        with patch.object(
            sessions, "command", side_effect=lambda *a, **kw: [sys.executable, *command(*a, **kw)]
        ):
            self.assertTrue(self.send("Summarize the finished report.")["sent"])
            self.assertIn("Summarize the finished report.", self.await_reply()["text"])
            self.assertTrue(self.app._detail(self.kernel)["finished"])
            before = self.kernel.store.head().hash
            self.assertTrue(self.send("Explain the last decision.")["sent"])
            self.assertIn("(resumed ", self.await_reply()["text"])
            self.assertIn("Explain the last decision.", self.await_reply()["text"])
            self.assertEqual(before, self.kernel.store.head().hash)
            with self.client.open(self.download("conversation"), timeout=5) as response:
                self.assertEqual(json.load(response)[-1]["who"], "lead")

    def test_downloads_saved_artifacts_logs_and_snapshot(self) -> None:
        outputs = self.root / "outputs"
        outputs.mkdir()
        picture = outputs / "Figure 1.svg"
        picture.write_bytes(b"<svg/>")
        log = self.root / "runs" / self.job / "output.log"
        log.parent.mkdir(parents=True)
        payload = b"run output\n" * 110_000
        log.write_bytes(payload)
        sessions._log(self.path, "Fixture diagnostics")
        with self.client.open(self.download("artifact", "report"), timeout=5) as response:
            self.assertEqual(response.read(), b"Saved report.")
            self.assertIn("Research%20report%20r%C3%A9sum%C3%A9.md", response.headers["Content-Disposition"])
        with self.client.open(self.download("extra", picture.name), timeout=5) as response:
            self.assertEqual(response.read(), b"<svg/>")
            self.assertEqual(response.headers["Content-Type"], "application/octet-stream")
        with self.client.open(self.download("run-log", self.job), timeout=5) as response:
            self.assertEqual(response.read(), payload)
        with self.client.open(self.download("project-report"), timeout=5) as response:
            self.assertIn(b"# Project report: Study follow-up", response.read())
        with self.client.open(self.download("session-log"), timeout=5) as response:
            self.assertIn(b"Fixture diagnostics", response.read())
        (self.root / "Research report résumé.md").unlink()
        files = self.app._detail(self.kernel)["files"]
        self.assertFalse(next(entry for entry in files if entry["kind"] == "report")["downloadable"])
        with self.assertRaises(HTTPError) as missing:
            self.client.open(self.download("artifact", "report"), timeout=5)
        self.assertEqual(missing.exception.code, 404)
        with self.assertRaises(HTTPError) as anonymous:
            urlopen(self.download("project-report"), timeout=5)
        self.assertEqual(anonymous.exception.code, 401)

    def test_reporting_preference_can_be_recorded_and_downloaded(self) -> None:
        question = self.kernel.ask(
            LEAD,
            "How should I prepare your final report?",
            ["Use the standard ARF Markdown report", "Use a specific format, venue or template"],
        )
        body = json.dumps(
            {"path": self.path, "question": question, "choice": 0, "text": "Use my conference template."}
        ).encode()
        request = Request(
            self.url + "/api/answer", body, {"Origin": self.url, "Content-Type": "application/json"}
        )
        with self.client.open(request, timeout=5):
            pass
        self.assertEqual(self.kernel.state().questions[-1]["answer"]["text"], "Use my conference template.")
        with self.client.open(self.download("project-report"), timeout=5) as response:
            self.assertIn(b"Use my conference template.", response.read())

    def test_watcher_waits_until_busy_lead_is_available(self) -> None:
        self.assertEqual(self.app.watch_runs(), [])
        self.kernel.job_settle(RUNNER, self.job, 1, 0)
        with (
            patch.object(self.app.chats, "read", side_effect=[{"busy": True}, {"busy": False}]),
            patch.object(self.app.chats, "tell", return_value=True) as tell,
        ):
            self.assertEqual(self.app.watch_runs(), [])
            tell.assert_not_called()
            self.assertEqual(self.app.watch_runs(), [self.path])
            self.assertEqual(self.app.watch_runs(), [])
            tell.assert_called_once()
