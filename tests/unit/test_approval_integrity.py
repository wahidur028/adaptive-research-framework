"""Decision snapshots and disk-backed prerequisites for team assignments."""

from pathlib import Path

import pytest
from test_kernel import BRIEF, _through
from test_web import _app, _get, _post, _study

from arf_kernel import tasks
from arf_kernel.kernel import Kernel, KernelError

LEAD = "research-lead"
OWNER = "coding-team"


@pytest.mark.parametrize("repeated", [False, True])
def test_approval_must_match_the_exact_previewed_brief(tmp_path: Path, repeated: bool) -> None:
    k = _study(tmp_path)
    app, headers = _app()
    request = {"path": str(tmp_path), "action": "confirm", "fields": {}}
    first = _post(app, headers, "/api/preview", request)
    assert "version 1" in first["explain"]["title"]
    k.brief_propose(LEAD, BRIEF if repeated else {"goal": "The replacement plan"})
    before = k.store.head()
    response = _post(app, headers, "/api/commit", {"nonce": first["nonce"]}, expect=409)
    assert "changed" in response["error"]
    assert not k.state().brief_confirmed and k.store.head() == before
    assert k.state().web_decisions == 0
    _post(app, headers, "/api/commit", {"nonce": first["nonce"]}, expect=400)
    fresh = _post(app, headers, "/api/preview", request)
    assert "version 2" in fresh["explain"]["title"]
    k.record_denial("Write", "An unrelated event must not invalidate the plan")
    _post(app, headers, "/api/commit", {"nonce": fresh["nonce"]})
    assert k.state().confirmed_version == 2 and k.state().web_decisions == 1
    assert k.store.verify().ok


def test_bulk_run_approval_never_includes_an_unseen_run(tmp_path: Path) -> None:
    k = _study(tmp_path, 3)
    k.runs_set("ask")
    k.job_reserve(OWNER, 1, "python first.py", "result one")
    app, headers = _app()
    request = {"path": str(tmp_path), "action": "allow", "fields": {"job": "all"}}
    first = _post(app, headers, "/api/preview", request)
    k.job_reserve(OWNER, 1, "python second.py", "result two")
    _post(app, headers, "/api/commit", {"nonce": first["nonce"]}, expect=409)
    assert not any(job["allowed"] for job in k.state().jobs.values())
    second = _post(app, headers, "/api/preview", request)
    assert "first.py" in second["show"] and "second.py" in second["show"]
    _post(app, headers, "/api/commit", {"nonce": second["nonce"]})
    assert all(job["allowed"] for job in k.state().jobs.values())


def assign(k: Kernel) -> str:
    return tasks.create(k, LEAD, OWNER, "Implement the design", [], ["solver.py"], ["Check the output"])


@pytest.mark.parametrize("kind", ["protocol", "technical-spec", "claims"])
@pytest.mark.parametrize("deleted", [False, True])
def test_tasks_verify_undeclared_prerequisites_and_recover(tmp_path: Path, kind: str, deleted: bool) -> None:
    k = _study(tmp_path, 3)
    name = assign(k)
    file = tmp_path / k.state().artifacts[kind]["path"]
    original = file.read_bytes()
    if deleted:
        file.unlink()
    else:
        file.write_bytes(original + b"\nChange")
    before = k.store.head()
    with pytest.raises(KernelError, match=kind):
        tasks.update(k, OWNER, name, "start")
    with pytest.raises(KernelError, match=kind):
        assign(k)
    visible = tasks.show(k, k.state(), name)
    assert not visible["current"] and visible["attempt"] == 0 and visible["status"] == "ready"
    app, headers = _app()
    listed = _get(app, headers, f"/api/study?path={tmp_path}")["team_tasks"][0]
    assert not listed["current"] and kind in listed["issue"]
    file.write_bytes(original)
    assert tasks.update(k, OWNER, name, "start")["attempt"] == 1
    assert k.store.head() == before


def test_changes_to_an_in_progress_task_block_handoff_but_not_unrelated_edits(tmp_path: Path) -> None:
    k = _through(tmp_path, 3)
    name = assign(k)
    (tmp_path / "notes.md").write_text("Working notes")
    tasks.update(k, OWNER, name, "start")
    (tmp_path / "solver.py").write_text("# result")
    (tmp_path / "protocol.md").write_text("Updated after the task started")
    with pytest.raises(KernelError, match="protocol"):
        tasks.update(k, OWNER, name, "finish", attempt=1, note="Complete")
    assert tasks.show(k, k.state(), name)["status"] == "running"


def test_design_team_can_still_prepare_the_current_stage_protocol(tmp_path: Path) -> None:
    k = _through(tmp_path, 2)
    (tmp_path / "protocol.md").write_text("Draft under review")
    name = tasks.create(k, LEAD, "architecture-team", "Design", [], ["protocol.md"], ["Check claims"])
    assert tasks.update(k, "architecture-team", name, "start")["attempt"] == 1
