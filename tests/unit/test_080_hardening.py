"""Cross-layer acceptance checks for launch eligibility, evidence, replay and portable I/O."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from test_follow_up_downloads import LEAD, RUNNER, study

from arf_kernel import claims, exposure, home, host, research, stats, web
from arf_kernel.cli import run_state, status
from arf_kernel.files import windows_name
from arf_kernel.kernel import Kernel, KernelError

ROOT = Path(__file__).resolve().parents[2]
LINKED_PROTOCOL = claims.template("protocol").replace(
    "- **Baselines**:",
    "- **Split policy**: split on stable document groups; reserve test groups\n"
    "- **Tuning budget**: the same validation budget for both methods\n"
    "- **Seeds or units**: record paired document IDs\n"
    "- **Decision rule**: require a positive lower confidence bound on the effect\n"
    "- **Baselines**:",
)
LINKED_AUDIT = """# Claim audit
## C01: Example claim
- **Status**: supported
- **Evidence basis**: recorded accuracy on the independent synthetic test
- **Proof**: comparison using the frozen rule
- **Evidence artifacts**: confirmation-result
- **Run IDs**: J1, J2
"""


def artifact(kernel: Kernel, kind: str, content: str) -> dict[str, Any]:
    name = f"{kind}.md"
    (kernel.root / name).write_text(content, encoding="utf-8")
    return kernel.artifact_register("research-team", kind, name)


def pass_stage(kernel: Kernel, stage: int) -> None:
    rule = kernel.state().stages[stage]
    for lane, verdict in (("report", "report"), ("accept", "accept")):
        for role in rule[lane]:
            ticket = kernel.review_request(LEAD, stage, role)
            kernel.review_submit(role, ticket, verdict, "Synthetic review")
    kernel.gate_pass(LEAD, stage)


class HardeningTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, {"ARF_HOME": str(self.tmp / "home")}, clear=False))

    def test_late_blocker_and_stale_approved_upstream_gate(self) -> None:
        kernel, _ = study(self.tmp / "study")
        state = kernel.state()
        original_gate = state.gates[3]
        job = kernel.job_reserve(RUNNER, 1, "true", expect="recorded test completion")
        kernel.job_allow(job)
        finding = kernel.finding_open("design-reviewer", 3, "critical", "a newly discovered design problem")
        with self.assertRaisesRegex(KernelError, "design gate"):
            kernel.job_reserve(RUNNER, 1, "true", expect="this must wait")
        with self.assertRaisesRegex(KernelError, "design gate"):
            kernel.job_dispatch(RUNNER, job)
        self.assertEqual(kernel.state().gates[3], original_gate)
        kernel.finding_resolve("design-reviewer", finding, "Checked the fix")
        artifact(kernel, "gap-claim", "New version of the gap")
        self.assertEqual(status(kernel, kernel.state())["next_gate"], 1)
        self.assertNotEqual(status(kernel, kernel.state())["workflow"], "COMPLETED")
        pass_stage(kernel, 1)
        with self.assertRaisesRegex(KernelError, "earlier accepted stage changed"):
            kernel.job_dispatch(RUNNER, job)
        self.assertEqual(kernel.state().jobs[job]["state"], "reserved")

    def test_latest_submission_controls_and_in_place_edits_stop_dispatch(self) -> None:
        kernel, _ = study(self.tmp / "study")
        job = kernel.job_reserve(RUNNER, 1, "true", expect="recorded test completion")
        kernel.job_allow(job)
        first = kernel.review_request(LEAD, 3, "design-reviewer")
        second = kernel.review_request(LEAD, 3, "design-reviewer")
        kernel.review_submit("design-reviewer", second, "accept", "Earlier submission")
        kernel.review_submit("design-reviewer", first, "reject", "Later submission")
        with self.assertRaisesRegex(KernelError, "design gate"):
            kernel.job_dispatch(RUNNER, job)
        revision = kernel.review_request(LEAD, 3, "design-reviewer")
        kernel.review_submit("design-reviewer", revision, "accept", "Reviewed new facts")
        path = kernel.root / kernel.state().artifacts["protocol"]["path"]
        before = path.read_bytes()
        path.write_bytes(before + b"\nUnregistered edit")
        with self.assertRaisesRegex(KernelError, "inputs changed"):
            kernel.job_dispatch(RUNNER, job)
        path.write_bytes(before)
        self.assertEqual(kernel.job_dispatch(RUNNER, job), "true")
        with self.assertRaisesRegex(KernelError, "at most once"):
            kernel.job_dispatch(RUNNER, job)

    def test_dispatch_status_argv_and_actual_run(self) -> None:
        kernel, old = study(self.tmp / "study")
        self.assertEqual(run_state(kernel, kernel.state(), old), "launch unverified")
        with self.assertRaisesRegex(KernelError, "budget unit"):
            kernel.budget_set(8, "gpu-hours")
        settings = kernel.root / "run settings.json"
        settings.write_text("{}", encoding="utf-8")
        argv = [sys.executable, "-c", "import sys; print(sys.argv[1])", "argument with & spaces"]
        arguments = [
            sys.executable,
            str(ROOT / "plugin" / "bin" / "arf"),
            "--as",
            RUNNER,
            "job",
        ]
        reserved = subprocess.run(
            [
                *arguments,
                "reserve",
                "1",
                json.dumps(argv),
                "--argv",
                "--input",
                settings.name,
                "--expect",
                "an exact argument",
            ],
            cwd=kernel.root,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        self.assertIn("J2", reserved.stdout)
        kernel.job_allow("J2")
        settings.write_text('{"changed":true}', encoding="utf-8")
        with self.assertRaisesRegex(KernelError, "reserved input changed"):
            kernel.job_dispatch(RUNNER, "J2")
        settings.write_text("{}", encoding="utf-8")
        subprocess.run(
            [*arguments, "start", "J2"],
            cwd=kernel.root,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline and kernel.state().jobs["J2"]["state"] != "settled":
            time.sleep(0.025)
        self.assertEqual(kernel.state().jobs["J2"]["exit_code"], 0)
        output = kernel.root / "runs" / "J2" / "output.log"
        self.assertEqual(output.read_text(encoding="utf-8").strip(), "argument with & spaces")
        self.assertTrue(kernel.store.verify())

    def test_busy_notice_survives_app_restart_and_stop_survives_another(self) -> None:
        kernel, first = study(self.tmp / "study")
        path = str(kernel.root)
        app = web.App(8737)
        self.assertEqual(app.watch_runs(), [])
        kernel.job_settle(RUNNER, first, 1, 0)
        app.chats.busy_for_test(path)
        self.assertEqual(app.watch_runs(), [])
        restarted = web.App(8738)
        with patch.object(restarted.chats, "tell", return_value=False) as tell:
            self.assertEqual(restarted.watch_runs(), [])
            tell.assert_called_once()
            self.assertFalse(tell.call_args.kwargs["queue_if_busy"])
        restarted = web.App(8738)
        with patch.object(restarted.chats, "tell", return_value=True) as tell:
            self.assertEqual(restarted.watch_runs(), [path])
            self.assertEqual(restarted.watch_runs(), [])
            tell.assert_called_once()
        second = kernel.job_reserve(RUNNER, 1, "true", expect="completion while held")
        kernel.job_allow(second)
        kernel.job_dispatch(RUNNER, second)
        restarted._chat_stop({"path": path})
        kernel.job_settle(RUNNER, second, 1, 0)
        following = web.App(8739)
        with patch.object(following.chats, "tell", return_value=True) as tell:
            self.assertEqual(following.watch_runs(), [])
            tell.assert_not_called()

    def test_browser_studies_require_linked_evidence(self) -> None:
        with patch.dict(os.environ, {"ARF_STUDIES": str(self.tmp / "browser-studies")}):
            app = web.App(8737)
            created = app._new_study({"name": "Study from the browser"})
        kernel = Kernel.open(Path(created["path"]))
        kernel.brief_propose(LEAD, {"goal": "A scoped empirical study"})
        self.assertEqual(kernel.state().brief["evidence_policy"], research.LINKED)
        kernel.brief_confirm(1)
        with self.assertRaisesRegex(KernelError, "already requires linked evidence"):
            kernel.brief_propose(LEAD, {"goal": "Same study", "evidence_policy": "legacy"})

    def test_windows_staging_does_not_replace_the_existing_install(self) -> None:
        from install_windows import stage

        selected = self.tmp / "user data é"
        previous = selected / "app"
        previous.mkdir(parents=True)
        protected = previous / "keep.txt"
        protected.write_text("preserve this", encoding="utf-8")
        staged = stage(selected, self.tmp / "Git for Windows" / "bash.exe")
        config = json.loads((staged / "arf-bin/launcher.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(config["python"]), Path(sys.executable).resolve())
        self.assertIn("windows_launcher.py", (staged / "arf-bin/arf.cmd").read_text(encoding="ascii"))
        self.assertTrue((staged / "plugin/bin/arf").is_file())
        self.assertEqual(protected.read_text(encoding="utf-8"), "preserve this")
        self.assertEqual(stage(selected, self.tmp / "bash.exe"), staged)

    def test_shared_installer_reports_and_routes_each_host(self) -> None:
        import install

        for system in ("Linux", "Darwin", "Windows"):
            with (
                self.subTest(system=system),
                patch("install.platform.system", return_value=system),
                patch("install.posix_python_version", return_value="3.11.0"),
                patch("install.shutil.which", side_effect=lambda program: f"/tool/{program}"),
                patch("install_windows.windows_executable", side_effect=lambda name: f"/tool/{name}.exe"),
                patch("install_windows.git_bash", return_value=self.tmp / "git-bash.exe"),
            ):
                facts = install.capabilities()
                self.assertEqual(facts["system"], system)
                self.assertTrue(facts["ready_to_install"])
                self.assertEqual(facts["signed_in_host"], "unverified")
                with (
                    patch.object(sys, "argv", ["install.py", "--check"]),
                    patch("builtins.print"),
                    patch("install.subprocess.run") as run,
                ):
                    self.assertEqual(install.main(), 0)
                    run.assert_not_called()
                flag = "--register" if system == "Windows" else "--no-page"
                with (
                    patch.object(sys, "argv", ["install.py", flag]),
                    patch("install.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run,
                ):
                    self.assertEqual(install.main(), 0)
                script = "install_windows.py" if system == "Windows" else "install.sh"
                options = ["-I"] if system == "Windows" else []
                self.assertEqual(run.call_args.args[0][1:], [*options, str(ROOT / script), flag])

    def test_stats_unequal_bound_and_explicit_algorithm(self) -> None:
        fixture = {"baseline": "a", "runs": {"a": [0, 0, 0], "b": [1, 1, 1, 2]}}
        ordinary = stats.analyse(fixture)
        self.assertAlmostEqual(ordinary["comparisons"]["b"]["p"], 1 / 35)
        self.assertFalse(any("cannot reach 0.05" in note for note in ordinary["notes"]))
        self.assertNotIn("algorithm", ordinary)
        data: dict[str, Any] = {
            "baseline": "a",
            "runs": {"a": [0, 1, 5, 7, 9], "b": [2, 4, 6, 10, 15], "c": [7, 3, 9, 21, 3]},
        }
        swapped = {**data, "runs": dict(reversed(list(data["runs"].items())))}
        stable = stats.analyse(data, algorithm="stable-v2")
        self.assertEqual(stable, stats.analyse(swapped, algorithm="stable-v2"))
        self.assertEqual(stable["algorithm"], "stable-v2")
        self.assertEqual(stats.SEED, 20261202)

    def test_portable_names_and_locked_home_updates(self) -> None:
        self.assertEqual(windows_name("con.txt"), "arf-con.txt")
        self.assertEqual(windows_name("Résultats 1.txt"), "Résultats 1.txt")
        self.assertIn("creationflags", host.detached_options(windows=True))
        self.assertEqual(host.detached_options(windows=False), {"start_new_session": True})
        self.assertTrue(host.process_alive(os.getpid()))
        self.assertFalse(host.process_alive(0))

        def set_value(n: int) -> None:
            home.set_setting(f"k{n}", str(n))

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(set_value, range(24)))
        self.assertEqual(len(json.loads((home.home() / "settings.json").read_text(encoding="utf-8"))), 24)


class LinkedEvidenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.kernel = Kernel.create(self.root, "Linked synthetic study")
        self.kernel.brief_propose(LEAD, {"goal": "Test linked evidence", "evidence_policy": research.LINKED})
        self.kernel.brief_confirm(1)
        self.kernel.budget_set(8, "runs")
        documents = {
            **claims.TEMPLATES,
            "protocol": LINKED_PROTOCOL,
            "exposure-score": json.dumps(exposure.template()),
        }
        for stage in self.kernel.state().stages[:6]:
            for kind in stage["artifacts"]:
                artifact(self.kernel, kind, documents.get(kind, f"Synthetic {kind}"))
            pass_stage(self.kernel, stage["id"])
        (self.root / "candidate.json").write_text('{"seed":17}', encoding="utf-8")

    def freeze(self, test: str, note: str = "") -> None:
        data = {"train": ["train-doc"], "validation": ["dev-doc"], "test": [test]}
        (self.root / "splits.json").write_text(json.dumps(data), encoding="utf-8")
        artifact(
            self.kernel,
            "analysis-freeze",
            "- **Split manifest**: splits.json\n"
            '- **Frozen inputs**: ["candidate.json"]\n'
            "- **Confirmation experiments**: E01, E02\n"
            f"- **Decision rule**: compare the registered metric to the reviewed criterion {note}\n",
        )

    def complete_run(self, experiment: str) -> str:
        job = self.kernel.job_reserve(RUNNER, 1, "true", "predeclared outcome", experiment, confirmation=True)
        self.kernel.job_allow(job)
        self.kernel.job_dispatch(RUNNER, job)
        self.kernel.check_dispatched_job(job)
        self.kernel.job_settle(RUNNER, job, 1, 0)
        self.kernel.job_result(RUNNER, job, "accuracy", "0.8", "fixture value")
        return job

    def test_split_overlap_and_invalid_time_are_refused(self) -> None:
        with self.assertRaisesRegex(KernelError, "overlapping"):
            self.freeze("train-doc")
        with self.assertRaisesRegex(claims.FormatError, "chronological"):
            research.split_units({"train": ["a"], "validation": [], "test": ["b"], "order": {"a": 3, "b": 2}})

    def test_confirmation_and_audit_are_bound_to_successful_runs_and_current_freeze(self) -> None:
        self.freeze("test-doc")
        with self.assertRaisesRegex(KernelError, "successful run"):
            artifact(self.kernel, "confirmation-result", "- **Run IDs**: J1")
        self.assertEqual(self.complete_run("E01"), "J1")
        with self.assertRaisesRegex(KernelError, "already started"):
            self.kernel.job_reserve(RUNNER, 1, "true", "predeclared outcome", "E01", confirmation=True)
        self.assertEqual(self.complete_run("E02"), "J2")
        artifact(self.kernel, "confirmation-result", "- **Run IDs**: J1, J2")
        with self.assertRaisesRegex(KernelError, "unique comma-separated"):
            artifact(self.kernel, "claim-audit", LINKED_AUDIT.replace("- **Run IDs**: J1, J2", ""))
        accepted = artifact(self.kernel, "claim-audit", LINKED_AUDIT)
        self.assertEqual(accepted["links"]["claims"]["C01"]["runs"], ["J1", "J2"])
        pass_stage(self.kernel, 6)
        self.freeze("test-doc", note="revised after seeing outcomes")
        with self.assertRaisesRegex(KernelError, "reuses held-out units"):
            self.kernel.job_reserve(RUNNER, 1, "true", "predeclared outcome", "E01", confirmation=True)
        with self.assertRaisesRegex(KernelError, "not launched under the current freeze"):
            artifact(self.kernel, "confirmation-result", "- **Run IDs**: J1, J2")
        self.freeze("new-test-doc", note="fresh independent test")
        fresh = self.kernel.job_reserve(RUNNER, 1, "true", "predeclared outcome", "E01", confirmation=True)
        self.kernel.job_allow(fresh)
        (self.root / "candidate.json").write_text('{"seed":18}', encoding="utf-8")
        with self.assertRaisesRegex(KernelError, "freeze or its recorded inputs changed"):
            self.kernel.job_dispatch(RUNNER, fresh)
        self.assertTrue(self.kernel.store.verify())


if __name__ == "__main__":
    unittest.main()
