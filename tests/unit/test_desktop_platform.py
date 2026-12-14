"""Cross-platform browser capabilities, private approvals and platform guards."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arf_kernel import home, machine, retention, routing_providers, routing_service, web, windows_access
from arf_kernel.routing.models import Hold


@pytest.mark.parametrize("host", ["win32", "darwin", "linux"])
def test_hybrid_host_policy(host: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(routing_service, "sys", SimpleNamespace(platform=host))
    routing_service._require_host()
    monkeypatch.setattr(routing_service, "sys", SimpleNamespace(platform="unrecognised"))
    with pytest.raises(Hold):
        routing_service._require_host()


def test_private_acl_policy() -> None:
    owner = "S-1-5-21-1-2-3-1001"
    windows_access._check_access(owner, owner, [(0, owner), (0, "S-1-5-18"), (0, "S-1-5-32-544")])
    windows_access._check_access(owner, owner, [(1, ""), (0, owner), (0, "S-1-3-0")])
    for entries in ([], [(0, "S-1-1-0")], [(0, "S-1-5-32-545")], [(5, owner)], [(0, "")]):
        with pytest.raises(Hold):
            windows_access._check_access(owner, owner, entries)
    with pytest.raises(Hold):
        windows_access._check_access(owner, "S-1-5-21-1-2-3-1002", [(0, owner)])


def test_actual_approval_store_and_guard() -> None:
    app = web.App(8914)
    assert not app.providers.path.exists()
    assert not app.providers.workers()
    app.providers.path.write_text(json.dumps({"version": 1, "grants": []}), encoding="utf-8")
    app.providers.path.chmod(0o600)
    assert not app.providers.workers()
    if sys.platform == "win32":
        windows_access.require_private(home.home())
        windows_access.require_private(app.providers.path)
    assert app._guard_selftest("reinstall")[0] == "ok"


def test_trash_on_an_unsupported_filesystem(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(home, "trash", lambda: {str(tmp_path): {"managed": "yes"}})
    monkeypatch.setattr(retention, "can_purge", lambda: False)
    overview = web.App(8914)._overview()
    assert overview["platform"] == sys.platform
    assert overview["trash"][0]["managed"]
    assert not overview["trash"][0]["can_purge"]


def test_check_decodes_provider_output_as_utf8() -> None:
    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert kwargs["encoding"] == "utf-8" and kwargs["errors"] == "replace"
        return subprocess.CompletedProcess(args, 0, "연구", "")

    assert web.App(8914, run=run)._ask(["provider", "--version"]) == "연구"


def test_windows_grant_replacement_retries_only_the_write(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class SharingViolation(PermissionError):
        winerror = 32

    attempts = []

    def busy(path: Path, text: str) -> None:
        attempts.append((path, text))
        if len(attempts) != 3:
            raise SharingViolation("sharing violation")

    monkeypatch.setattr(routing_providers, "atomic_text", busy)
    monkeypatch.setattr(routing_providers, "time", SimpleNamespace(sleep=lambda _: None))
    path = tmp_path / "approvals.json"
    routing_providers._publish(path, "test")
    assert attempts == [(path, "test")] * 3
    with pytest.raises(PermissionError):
        routing_providers._publish(path, "another")
    assert len(attempts) == 9


def test_machine_reports_native_memory() -> None:
    total, available = machine._memory()
    assert total >= 0
    if sys.platform == "win32":
        assert 0 <= available <= total
