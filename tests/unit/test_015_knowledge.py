"""Memory selection, privacy, contradictions and cross-project review."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_cli import _arf
from test_continuity import LEAD, NOTE, OWNER, verify
from test_web import HOST, _app, _post, _study

from arf_kernel import continuity, memory, permissions
from arf_kernel.kernel import Kernel, KernelError


def write(k: Kernel, text: str, **attrs: Any) -> str:
    key = str(memory.add(k, OWNER, {**NOTE, "text": text, "topic": "", "evidence": "Table A", **attrs})["id"])
    verify(k, key)
    return key


def test_structured_and_private_memory_survive_reopen(tmp_path: Path) -> None:
    k = _study(tmp_path)
    head = k.store.head()
    write(k, "Use a fixed seed.", tags="Split, split, Sampling", category="procedural")
    write(k, "My private reminder", tags="onlyme", private=True)
    k.store.close()
    k = Kernel.open(tmp_path)
    assert k.store.head() == head
    data = memory.query(
        k, LEAD, "recall", filters={"category": "procedural", "tag": "SPLIT", "author": "researcher"}
    )
    assert data["total"] == 1 and data["items"][0]["tags"] == ["split", "sampling"]
    assert memory.query(k, OWNER, "search", filters={"scope": "private"})["total"] == 1
    for role in [LEAD, *permissions.TEAMS]:
        assert not memory.query(k, role, "semantic", "reminder")["total"]
    for mode in ["search", "history", "recall", "semantic", "health", "pending"]:
        assert "private reminder" not in json.dumps(memory.query(k, LEAD, mode))
    assert "private reminder" not in continuity.snapshot(k)["text"]
    memory.export(k)
    assert "private reminder" not in memory.local(k, "knowledge/negative.md").read_text()
    with pytest.raises(KernelError):
        memory.add(k, LEAD, {**NOTE, "private": True})
    with pytest.raises(KernelError):
        memory.add(k, OWNER, {**NOTE, "claim": "accuracy"})
    with pytest.raises(KernelError):
        memory.add(k, OWNER, {**NOTE, "related": "M0003"})
    assert (
        _arf(
            tmp_path, "--as", "research-team", "memory", "semantic", "randomness", "--tag", "split"
        ).returncode
        == 0
    )
    assert "Use a fixed seed" in _arf(tmp_path, "memory", "semantic", "randomness", "--tag", "split").stdout


@pytest.mark.parametrize(
    ("first", "second", "rule"),
    [
        ("The baseline passed.", "The baseline failed.", "polarity"),
        ("Calibration is stable.", "Calibration is not stable.", "polarity"),
        ("The test accuracy was 92%.", "The test accuracy was 89%.", "number"),
        ("The result remained stable.", "The second report has a different result.", "claim"),
    ],
)
def test_contradictions_need_pairwise_review(tmp_path: Path, first: str, second: str, rule: str) -> None:
    k = _study(tmp_path)
    a = write(k, first, **({"claim": "trial 1 accuracy", "value": "0.8"} if rule == "claim" else {}))
    b = write(k, second, **({"claim": "Trial 1 accuracy", "value": "0.9"} if rule == "claim" else {}))
    items = memory.query(k, OWNER, "conflicts")["items"]
    assert len(items) == 2 and items[1]["checks"] == [{"other": b, "rule": rule}]
    assert not memory.query(k, LEAD, "semantic", "baseline")["total"]
    assert not memory.query(k, LEAD, "recall")["total"]
    assert first not in continuity.snapshot(k)["text"]
    payload = {
        "id": a,
        "revision": items[1]["revision"],
        "other": b,
        "other_revision": items[0]["revision"],
        "reason": "Different evaluation subsets.",
    }
    for actor, record in [
        (LEAD, payload),
        (OWNER, {**payload, "other_revision": "older"}),
        (OWNER, {**payload, "reason": ""}),
    ]:
        with pytest.raises(KernelError):
            memory.distinguish(k, actor, record)
    memory.distinguish(k, OWNER, payload)
    assert memory.query(k, LEAD, "recall")["total"] == 2
    assert memory.query(k, OWNER, "history", a)["items"][0]["history"][-1]["action"] == "distinguish"
    with pytest.raises(KernelError):
        memory.distinguish(k, OWNER, payload)


def test_conflict_visibility_and_scope(tmp_path: Path) -> None:
    k = _study(tmp_path)
    write(k, "First split passed.")
    write(k, "First split failed.", private=True)
    assert memory.query(k, LEAD, "recall")["total"] == 1
    pending = memory.add(k, "writing-team", {**NOTE, "text": "First split failed.", "topic": ""})
    view = memory.query(k, "coding-team", "search")
    assert "pending review" in str(view) and pending["id"] not in str(view)
    assert memory.query(k, "coding-team", "semantic", "split")["total"] == 0


def test_semantic_corpus_and_opt_in_lsa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    k = _study(tmp_path)
    for t in (
        "Quasar uses lunar optics",
        "Prism uses lunar optics",
        "Paper submitted to journal",
        "A fixed random seed improves reproducibility",
    ):
        write(k, t)
    assert not memory.query(k, LEAD, "search", "replication")["total"]
    match = memory.query(k, LEAD, "semantic", "replication")["items"][0]
    assert "reproducibility" in match["text"] and "concept" in match["match"]["signals"]
    local = memory.query(k, LEAD, "semantic", "quasar")
    assert "Prism" in local["items"][1]["text"] and "context" in local["items"][1]["match"]["signals"]
    assert not memory.query(k, LEAD, "semantic", "unrecognizedterm")["total"]
    assert memory.query(k, LEAD, "semantic", "quasar", limit=1, offset=1)["items"] == local["items"][1:]
    pytest.importorskip("sklearn")
    monkeypatch.setenv("ARF_MEMORY_LSA", "1")
    active = memory.query(k, LEAD, "semantic", "replication")
    assert "LSA" in active["engine"] and "reproducibility" in active["items"][0]["text"]


def test_selected_sources_only_and_import_recheck(tmp_path: Path) -> None:
    folders = [tmp_path / name for name in ("one", "two", "dest")]
    for folder in folders:
        folder.mkdir()
    first, second, dest = map(_study, folders)
    key = write(first, "Replication protocol", category="procedural", tags="testing")
    write(first, "Replication secret", private=True)
    write(first, "Replication todo", category="prospective")
    write(first, "Replication A", topic="rep")
    write(first, "Replication B", topic="rep")
    write(second, "Replication hidden")
    app, h = _app()
    url = "/api/memory/compare"
    data = {"path": str(dest.root), "consent": True, "studies": [str(first.root)], "q": "reproduce"}
    assert app.handle("POST", url, HOST, b"{}")[0] == 401
    _post(app, h, url, {**data, "consent": False}, expect=400)
    for paths in [[], [str(dest.root)], ["unlisted"], [str(first.root)] * 2]:
        _post(app, h, url, {**data, "studies": paths}, expect=400)
    page = _post(app, h, url, data)
    assert page["total"] == 1
    n = page["items"][0]
    assert n["id"] == key and n["text"] == "Replication protocol" and "history" not in n
    assert not memory.query(dest, OWNER, "search")["total"]
    payload = {
        "path": str(dest.root),
        "action": "import",
        "id": key,
        "from": str(first.root),
        "head": page["head"],
        "revision": n["revision"],
        "study": n["study"],
    }
    _post(app, h, "/api/memory", {**payload, "head": "stale"}, expect=409)
    imported = _post(app, h, "/api/memory", payload)
    assert imported["tags"] == ["testing"] and imported["state"] == "proposed"
    assert not memory.query(dest, LEAD, "semantic", "replication")["total"]
    verify(dest)
    assert not _post(app, h, url, {**data, "path": str(second.root), "studies": [str(dest.root)]})["total"]
    memory.review(first, OWNER, "invalidate", key, n["revision"], "Evidence changed.")
    _post(app, h, "/api/memory", payload, expect=409)
    assert not _post(app, h, url, data)["total"]
