"""Local work, required evidence, cross-team dependencies, guard boundaries and recovery."""

from __future__ import annotations

import json
import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from test_016_local import OLLAMA, Local
from test_016_local import local as fake_provider
from test_assistants import _idle
from test_kernel import _complete, _through
from test_tasks import assign, review
from test_web import _app, _post, _study

from arf_kernel import checklist as c
from arf_kernel import cli, continuity, guard, home, tasks, web
from arf_kernel.codex_tools import ROLES, StudyTools, instructions
from arf_kernel.kernel import Kernel, KernelError

provider = fake_provider
LEAD = c.LEAD
TEAM = "research-team"
REVIEW = c.VERIFIER


def row(k: Kernel, key: str) -> dict[str, Any]:
    return c._row(c.board(k), key)


def change(k: Kernel, key: str, actor: str, action: str, **extra: Any) -> dict[str, Any]:
    return c.act(k, actor, key, action, row(k, key)["stamp"], **extra)


def deliver(k: Kernel, key: str, owner: str = LEAD) -> None:
    (k.root / f"{key}.md").write_text("Result and reasoning for " + key)
    change(k, key, owner, "start")
    change(k, key, owner, "submit", output=f"{key}.md", note=f"Result for {key}", location="first paragraph")


def verify(k: Kernel, key: str) -> None:
    change(k, key, REVIEW, "verify", note="Compared the supplied result with its objective and inputs.")


def test_critical_substep_blocks_globally_and_its_parent(tmp_path: Path) -> None:
    k = _study(tmp_path)
    root = c.add(k, c.USER, "Prepare the report")[0]
    branch = c.delegate(k, TEAM, "Parent T1\nReconcile the data")[0]
    step = c.add(k, TEAM, "Check missing values", parent=branch, owner=TEAM, due="decision")[0]
    assert row(k, root)["children"] == [branch]
    assert row(k, branch)["children"] == [step]
    assert row(k, step)["due"] == "decision"
    change(k, step, TEAM, "block", note="Waiting for raw inputs")
    for key, owner in ((root, LEAD), (branch, TEAM)):
        with pytest.raises(KernelError):
            change(k, key, owner, "start")
    with pytest.raises(KernelError, match="required tasks"):
        k.brief_confirm(1)
    with pytest.raises(KernelError):
        c.add(k, "writing-team", "change another team", parent=step, owner="writing-team")
    deliver(k, step, TEAM)
    with pytest.raises(KernelError):
        change(k, step, TEAM, "verify", note="trust my work")
    verify(k, step)
    k.brief_confirm(1)
    deliver(k, branch, TEAM)
    verify(k, branch)
    deliver(k, root)
    verify(k, root)
    assert c.board(k)["summary"]["verified"] == 3
    reopened = Kernel.open(tmp_path)
    assert c.board(reopened)["summary"]["open"] == 0
    (tmp_path / f"{step}.md").write_text("changed after verification")
    assert [row(reopened, key)["status"] for key in (step, branch, root)] == ["stale"] * 3
    assert "3 open" in continuity.snapshot(reopened)["text"]


def test_block_before_decision_rechecked_at_dispatch(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    job = k.job_reserve("experiment-team", 2, "python train.py", expect="improvement", experiment="E01")
    c.add(k, c.USER, "Check licence terms", due="decision")
    with pytest.raises(KernelError, match="required tasks"):
        k.job_dispatch("experiment-team", job)
    assert k.state().jobs[job]["state"] == "reserved"
    deliver(k, "T1")
    verify(k, "T1")
    k.job_dispatch("experiment-team", job)
    (tmp_path / "T1.md").unlink()
    with pytest.raises(KernelError, match="required tasks"):
        k.check_dispatched_job(job)


def test_final_completion_and_changes_do_not_rewrite_old_approvals(tmp_path: Path) -> None:
    k = _through(tmp_path, 6)
    c.add(k, c.USER, "Audit the release")
    with pytest.raises(KernelError, match="required tasks"):
        _complete(k, 7)
    assert cli.workflow(k, k.state()) != "COMPLETED"
    deliver(k, "T1")
    with pytest.raises(KernelError):
        k.gate_pass(LEAD, 7)
    verify(k, "T1")
    k.gate_pass(LEAD, 7)
    assert cli.workflow(k, k.state()) == "COMPLETED"
    before = k.store.head()
    (tmp_path / "T1.md").write_text("modified")
    assert k.pending_stage(k.state()) == 7
    assert k.store.head() == before and k.store.verify().ok


def test_twenty_pdfs_and_full_independent_page_coverage(tmp_path: Path) -> None:
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    if not shutil.which("pdfinfo") or not shutil.which("pdftotext"):
        pytest.skip("Needs Poppler")
    k = _study(tmp_path)
    folder = tmp_path / "researcher-files" / "papers"
    folder.mkdir(parents=True)
    for i in range(20):
        pdf = canvas.Canvas(str(folder / f"{i:02d}.pdf"))
        for page in range(2):
            pdf.drawString(60, 600, f"Distinct paper {i}, page {page + 1}")
            pdf.showPage()
        pdf.save()
    req = c.Request(
        "Selected papers", "I added files for you.", ["papers/", "papers/00.pdf"], "decision", "tools"
    )
    c.capture(k, req, "tools")
    assert c.board(k)["summary"]["total"] == 20
    for n in range(1, 21):
        key = f"T{n}"
        change(k, key, LEAD, "start")
        args = {"output": key + ".md", "location": "p1–2", "note": f"Compared both pages of paper {n}"}
        (tmp_path / (key + ".md")).write_text(f"Analysis of paper {n}")
        if n == 20:
            assert c.board(k)["summary"]["files_verified"] == 19
            with pytest.raises(KernelError, match="required tasks"):
                k.brief_confirm(1)
            change(k, key, LEAD, "read", start=1)
            with pytest.raises(KernelError, match="all 2 pages"):
                change(k, key, LEAD, "submit", **args)
            change(k, key, LEAD, "partial", note="Only page 1 so far")
        result = change(k, key, LEAD, "read", start=1, end=2)
        assert "page 2" in result["text"]
        change(k, key, LEAD, "submit", **args)
        if n == 20:
            with pytest.raises(KernelError, match="all 2 pages"):
                verify(k, key)
        change(k, key, REVIEW, "read", start=1, end=2)
        verify(k, key)
    assert c.board(k)["summary"]["files_verified"] == 20
    k.brief_confirm(1)
    (folder / "02.pdf").write_bytes(b"different file")
    assert c.board(k)["summary"]["files_verified"] == 19
    assert row(k, "T3")["status"] == "stale"


def test_producer_deliveries_need_review_and_recheck(tmp_path: Path) -> None:
    k = review(tmp_path)
    key = assign(k, "draft.md")
    tasks.update(k, "writing-team", key, "start")
    child = c.add(k, "writing-team", "Compare versions", owner="writing-team", parent=key)[0]
    (tmp_path / "draft.md").write_text("Team output")
    with pytest.raises(KernelError, match="child"):
        tasks.update(k, "writing-team", key, "finish", attempt=1, note="looks ready")
    deliver(k, child, "writing-team")
    verify(k, child)
    tasks.update(k, "writing-team", key, "finish", attempt=1, note="Delivered version two")
    assert row(k, key)["status"] == "submitted"
    assert c.blockers(k, k.state(), k.state().stage)
    verify(k, key)
    assert c.board(k)["summary"]["open"] == 0
    (tmp_path / "draft.md").write_text("Modified after review")
    assert row(k, key)["status"] == "stale"
    tasks.update(k, LEAD, key, "retry", attempt=1, note="Redo the delivery")
    assert row(k, key)["status"] == "pending"


def test_cli_and_broker_bind_roles_and_isolate_reviewer(tmp_path: Path) -> None:
    k = _study(tmp_path)
    owner = StudyTools(tmp_path, LEAD)

    def call(broker: StudyTools, *args: str) -> tuple[bool, str]:
        return broker.call("arf_command", {"args": ["todo", *args]})

    assert call(owner, "add", "Verify code coverage")[0]
    deliver(k, "T1")
    token = row(k, "T1")["stamp"]
    for actor in [LEAD, TEAM, "design-reviewer"]:
        broker = StudyTools(tmp_path, actor)
        for action in ["verify", "waive", "reopen"]:
            assert not call(broker, action, "T1", "--stamp", token, "--note", "false completion")[0]
    verifier = StudyTools(tmp_path, REVIEW)
    assert not verifier.call("arf_write_file", {"path": "T1.md", "text": "replace"})[0]
    assert call(verifier, "verify", "T1", "--stamp", token, "--note", "Independent review of output")[0]
    assert not call(verifier, "verify", "T1", "--stamp", token, "--note", "replay")[0]
    assert row(k, "T1")["status"] == "verified"
    assert not owner.call("arf_command", {"args": ["--as", REVIEW, "todo", "verify", "T1"]})[0]


def test_reviewer_assignments_have_independent_review(tmp_path: Path) -> None:
    k = _study(tmp_path)
    key = c.delegate(k, REVIEW, "Check methods")[0]
    deliver(k, key, REVIEW)
    with pytest.raises(KernelError):
        verify(k, key)
    change(k, key, "adjudicator", "verify", note="Compared the report against the methods")
    assert row(k, key)["status"] == "verified"


def test_broker_and_claude_capture_before_delegation(tmp_path: Path) -> None:
    k = _study(tmp_path)
    c.add(k, c.USER, "Prepare report")

    def worker(role: str, order: str) -> tuple[bool, str]:
        assert row(k, "T2")["owner"] == role and "T2" in order
        return True, "I finished everything."

    ok, text = StudyTools(tmp_path, LEAD, worker).call(
        "arf_assign_team", {"role": TEAM, "task": "Analyse data"}
    )
    assert ok and "T2 pending" in text
    hook = {
        "cwd": str(tmp_path),
        "session_id": "mock",
        "tool_name": "Agent",
        "tool_input": {
            "subagent_type": "arf:writing-team",
            "prompt": "Parent T1\nCheck captions\nCheck references",
        },
    }
    assert guard.run(json.dumps(hook)) == (0, "")
    assert row(k, "T1")["children"] == ["T2", "T3", "T4"]
    hook["agent_type"] = "arf:research-team"
    assert guard.decide(hook)[0] == "deny"
    hook["tool_name"] = "Bash"
    hook["tool_input"] = {"command": "arf --as evidence-verifier todo verify T2 --note forged"}
    assert guard.decide(hook)[0] == "deny"
    assert c.board(k)["summary"]["open"] == 4


def test_web_waiver_is_explicit_single_use_and_bound_to_state(tmp_path: Path) -> None:
    k = _study(tmp_path)
    app, h = _app()
    p = {"path": str(tmp_path)}
    route = "/api/tasks"
    _post(app, {"Host": h["Host"], "Origin": h["Origin"]}, route, p, expect=401)
    _post(app, h, route, {**p, "action": "verify"}, expect=400)
    c.add(k, c.USER, "Task A\nTask B")
    view = _post(app, h, route, p)
    change_plan = {
        **p,
        "id": "T1",
        "expected": view["stamp"],
        "action": "waive",
        "note": "Out of scope after change",
    }
    preview = _post(app, h, route, change_plan)
    assert row(k, "T1")["status"] == "pending"
    change(k, "T2", LEAD, "start")
    _post(app, h, route, {"nonce": preview["nonce"]}, expect=409)
    preview = _post(app, h, route, {**change_plan, "expected": c.board(k)["stamp"]})
    updated = _post(app, h, route, {"nonce": preview["nonce"]})
    assert updated["summary"]["waived"] == 1 and updated["summary"]["verified"] == 0
    _post(app, h, route, {"nonce": preview["nonce"]}, expect=409)
    assert row(k, "T1")["history"][-1]["by"] == c.USER
    preview = _post(app, h, route, {**change_plan, "action": "reopen", "expected": updated["stamp"]})
    assert _post(app, h, route, {"nonce": preview["nonce"]})["summary"]["open"] == 2


def test_replay_dependencies_invalid_evidence_and_corruption(tmp_path: Path) -> None:
    k = _study(tmp_path)
    key = c.add(k, LEAD, "Produce result")[0]
    c.add(k, LEAD, "Explain it", depends=[key])
    stamp = row(k, key)["stamp"]

    def attempt(_: int) -> bool:
        other = Kernel.open(tmp_path)
        try:
            c.act(other, LEAD, key, "start", stamp)
            return True
        except KernelError:
            return False
        finally:
            other.store.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(attempt, range(2))) == 1
    (tmp_path / "empty").write_bytes(b"")
    (tmp_path / "researcher-files").mkdir()
    (tmp_path / "researcher-files/in.txt").write_text("original")
    if os.name != "nt":
        (tmp_path / "link").symlink_to(tmp_path / "researcher-files/in.txt")
        os.link(tmp_path / "researcher-files/in.txt", tmp_path / "hard")
    for path in [".arf/record.db", "../outside", "empty", "researcher-files/in.txt", "link", "hard"]:
        with pytest.raises(KernelError):
            change(k, key, LEAD, "submit", output=path, note="work", location="first page")
    deliver(k, key)
    verify(k, key)
    deliver(k, "T2")
    verify(k, "T2")
    assert c.board(k)["summary"]["open"] == 0
    change(k, key, c.USER, "reopen", note="Recheck this result", researcher=True)
    assert row(k, "T2")["status"] == "stale"
    k.store._db.execute("UPDATE meta SET value='damaged' WHERE key=?", (c.KEY,))
    assert c.summary(k, k.state())["error"] and c.blockers(k, k.state(), 7)
    with pytest.raises(KernelError):
        k.brief_confirm(1)


def test_decision_and_handoff_previews_expire_on_task_change(tmp_path: Path, provider: Local) -> None:
    k = _study(tmp_path)
    app, h = _app(which=lambda _: None)
    path = str(tmp_path)
    _post(app, h, "/api/settings", {"assistant": "ollama", "model": OLLAMA, "mode": "chat"})
    approval = _post(app, h, "/api/preview", {"path": path, "action": "confirm", "fields": {"version": 1}})
    prompt = "1. Run the benchmark\n2. Compare the two reports"
    _post(app, h, "/api/chat/send", {"path": path, "text": prompt})
    chat = _idle(app.chats, path)
    assert "0/2" in chat["entries"][-1]["audit"] and "tools" not in provider.turns[-1]
    _post(app, h, "/api/commit", {"nonce": approval["nonce"]}, expect=409)
    assert not k.state().brief_confirmed
    snapshot = continuity.snapshot(k)
    assert "T1" in snapshot["text"] and prompt not in snapshot["text"]
    change(k, "T1", LEAD, "start")
    assert snapshot["digest"] != continuity.snapshot(k)["digest"]
    _post(app, h, "/api/chat/send", {"path": path, "text": "Discuss the next step", "tracking": "discussion"})
    _idle(app.chats, path)
    assert len(c.board(k)["items"]) == 2
    plan = _post(app, h, "/api/history-action", {"path": path, "action": "clear"})
    _post(app, h, "/api/history-action", {"nonce": plan["nonce"]})
    assert c.board(k)["summary"]["open"] == 2 and not app.chats.read(path, 0)["entries"]


def test_browser_local_global_tasks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: Local) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        pytest.skip("Needs Chromium")
    monkeypatch.setenv("ARF_STUDIES", str(tmp_path / "studies"))
    home.set_settings(
        {"assistant": "ollama", "ollama_model": OLLAMA, "ollama_mode": "chat", "ollama_port": provider.port}
    )
    server, app = web.make_server(0, which=lambda _: None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True, args=["--disable-gpu"])
            page = browser.new_page(viewport={"width": 1350, "height": 920})
            page.set_default_timeout(8000)
            errors: list[str] = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"http://127.0.0.1:{app.port}/login?key={app.login_key()}")
            page.fill("#new-name", "Replication study")
            page.click("#start-study")
            page.select_option("#task-tracking", "decision")
            page.fill("#say", "1. Check cohort exclusions\n2. Verify the baseline measurements")
            page.click("#send")
            playwright.expect(page.locator("#talk .task-audit")).to_contain_text("0/2")
            playwright.expect(page.locator("#study-tasks")).to_contain_text("2 open")
            page.click("#study-tasks")
            playwright.expect(page.locator(".task-card")).to_have_count(2)
            page.locator('[data-task="T1"] > summary').click()
            page.locator('[data-task="T1"]').get_by_text("Add step", exact=True).click()
            page.fill("#task-text", "Inspect the missing value codes")
            page.select_option("#task-owner", "research-team")
            page.click("#preview-task")
            page.click("#confirm-task")
            playwright.expect(page.locator(".task-card")).to_have_count(3)
            page.select_option("#task-scope", "research-team")
            playwright.expect(page.locator(".task-card")).to_have_count(1)
            page.click('[data-task="T3"] > summary')
            playwright.expect(page.locator("#task-panel")).to_contain_text("Parent T1")
            page.set_viewport_size({"width": 320, "height": 760})
            page.emulate_media(color_scheme="dark")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator('[data-task="T3"]').get_by_text("Waive", exact=True).click()
            page.fill("#task-text", "Handled by the data custodian")
            page.click("#preview-task")
            playwright.expect(page.locator("#task-panel pre")).to_contain_text("waived")
            page.click("#confirm-task")
            playwright.expect(page.locator("#dialog")).to_contain_text("1 waived")
            page.select_option("#task-filter", "waived")
            playwright.expect(page.locator(".task-card")).to_have_count(1)
            assert len(provider.turns) == 1 and not errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize("role", ROLES)
def test_every_delegated_role_has_both_scopes(tmp_path: Path, role: str) -> None:
    k = _study(tmp_path)
    assert "Local and study checks for every assignment" in instructions(role)
    c.add(k, LEAD, "Check the report")
    c.delegate(k, role, "Parent T1\nValidate the counts")
    old = row(k, "T1")["stamp"]
    c.add(k, role, "Check duplicates", owner=role, parent="T2", due="decision")
    change(k, "T3", role, "block", note="Missing raw data")
    status = c.delegation_status(c.board(k), role, ["T2"])
    assert f"{role} · 2 open" in status and "T3 " + role + " blocked" in status
    assert "3 open" in status and "1 before decision" in status
    assert old != row(k, "T1")["stamp"]
    with pytest.raises(KernelError):
        change(k, "T3", role, "waive", note="skip step")
    with pytest.raises(KernelError):
        change(k, "T3", role, "verify", note="I am finished")
    with pytest.raises(KernelError):
        change(k, "T2", role, "start")
    with pytest.raises(KernelError):
        k.runs_set("auto")
    with pytest.raises(KernelError):
        k.budget_set(100, "minutes")
    k.runs_set("ask")
    assert not StudyTools(tmp_path, role, lambda *args: (True, "ok")).call(
        "arf_assign_team", {"role": TEAM, "task": "Unapproved delegation"}
    )[0]
    assert len(c.board(k)["items"]) == 3


def test_all_team_checks_require_distinct_findings(tmp_path: Path) -> None:
    k = review(tmp_path)
    key = tasks.create(
        k, LEAD, TEAM, "Synthesis", [], ["synthesis.md"], ["Verify extractions", "Recalculate totals"]
    )
    tasks.update(k, TEAM, key, "start")
    (tmp_path / "synthesis.md").write_text("Extracted 18 rows. Two exclusions left 16 rows.")
    tasks.update(k, TEAM, key, "finish", attempt=1, note="Included table")
    assert row(k, key)["checks"] == ["Recalculate totals", "Verify extractions"]
    for checks in ([], ["checked"], ["same", "same"]):
        with pytest.raises(KernelError, match="distinct"):
            change(k, key, REVIEW, "verify", note="Checked the document", checks=checks)
    findings = ["Recounted 16 after exclusions", "Checked all 18 extracted rows against the original"]
    result = change(k, key, REVIEW, "verify", note="Reproduced the report", checks=findings)
    assert result["status"] == "verified" and findings[1] in result["history"][-1]["note"]


def test_hook_protects_study_sources_and_unknown_roles(tmp_path: Path) -> None:
    _study(tmp_path)
    hook: dict[str, Any] = {"cwd": str(tmp_path), "session_id": "demo", "tool_name": "Bash"}
    for command in ("rm researcher-files/input.md", "echo text > researcher-files/input.md"):
        hook["tool_input"] = {"command": command}
        assert guard.decide(hook)[0] == "deny"
    hook.update(tool_name="Read", agent_type="unassigned", tool_input={"file_path": ".arf/record.db"})
    assert guard.decide(hook)[0] == "deny"


def test_automatic_deadline_and_explicit_discussion(tmp_path: Path) -> None:
    k = _study(tmp_path)
    request = "Before taking any decision, verify both cohorts."
    for policy in ("discussion", "auto"):
        c.capture(k, c.Request(request, request, [], policy, "chat"), "chat")
    assert c.board(k)["summary"]["urgent"] == 1
    assert c.board(k)["summary"]["total"] == 1
    assert row(k, "T1")["title"] == request


def test_shared_report_has_a_distinct_location_for_each_file(tmp_path: Path) -> None:
    k = _study(tmp_path)
    folder = tmp_path / "researcher-files"
    folder.mkdir()
    for name in ("a.txt", "b.txt"):
        (folder / name).write_text(name)
    c.capture(k, c.Request("Files", "I added files for you.", ["a.txt", "b.txt"], "final", "tools"), "tools")
    (tmp_path / "table.txt").write_text("a results\nb results")
    for key in ("T1", "T2"):
        change(k, key, LEAD, "start")
    change(k, "T1", LEAD, "submit", output="table.txt", location="Row 1", note="a results")
    with pytest.raises(KernelError, match="own evidence location"):
        change(k, "T2", LEAD, "submit", output="table.txt", location="ROW   1", note="b results")
    change(k, "T2", LEAD, "submit", output="table.txt", location="Row 2", note="b results")
    assert c.board(k)["summary"]["counts"] == {"submitted": 2}


def test_critical_blocker_surfaces_beyond_first_page(tmp_path: Path) -> None:
    k = _study(tmp_path)
    keys = c.add(k, LEAD, "\n".join(f"Work item {n}" for n in range(35)), owner=TEAM)
    for key in keys[:6]:
        change(k, key, TEAM, "block", note="Awaiting evidence")
    urgent = c.add(k, TEAM, "Resolve duplicates", parent=keys[-1], owner=TEAM, due="decision")[0]
    change(k, urgent, TEAM, "block", note="Missing register")
    view = c.board(k)
    assert view["summary"]["attention"][0].startswith(urgent + " ")
    assert view["summary"]["more_attention"] == 3
    assert f"{urgent} blocked" in c.local_summary(view, TEAM)
    assert "36 open" in c.describe(view["summary"])
    with pytest.raises(KernelError, match=urgent):
        k.brief_confirm(1)
