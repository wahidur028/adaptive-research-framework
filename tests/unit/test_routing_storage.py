"""Regressions for New study defaults on Linux homes with umask 0002."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from test_web import _app, _post

from arf_kernel import home

ROOT = Path(__file__).resolve().parents[2]
VIEW = {"action": "view", "path": ""}
VALID = '{"version":1,"grants":[]}'
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux installer and provider storage")


def install(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(ROOT / "install-linux.sh"), *args],
        cwd=folder,
        env={
            "HOME": str(folder),
            "SHELL": "/bin/bash",
            "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        },
        umask=0o002,
        timeout=20,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("previous", [None, 0o775, 0o770, 0o755, 0o700])
def test_new_and_existing_default_installation(
    tmp_path: Path, previous: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / ".adaptive-research-framework"
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ARF_HOME", raising=False)
    if previous is not None:
        base.mkdir()
        base.chmod(previous)
        untouched = base / "research.txt"
        untouched.write_text("unchanged")
        untouched.chmod(0o640)
    assert install(tmp_path, "--check").returncode == 0
    assert (stat.S_IMODE(base.stat().st_mode) if base.exists() else None) == previous
    done = install(tmp_path, "--no-page")
    assert done.returncode == 0, done.stderr
    assert stat.S_IMODE(base.stat().st_mode) == (0o755 if previous == 0o755 else 0o700)
    if previous is not None:
        assert untouched.read_text() == "unchanged" and stat.S_IMODE(untouched.stat().st_mode) == 0o640
    app, headers = _app(which=lambda _: None)
    form = _post(app, headers, "/api/routing", VIEW)
    assert form["value"] == {"mode": "single"} and not form["choices"]
    assert not (base / "routing-providers.json").exists()


@pytest.mark.parametrize("case", ["linked-directory", "world-writable", "existing-record", "linked-record"])
def test_install_does_not_promote_unsafe_data_or_follow_links(tmp_path: Path, case: str) -> None:
    base = tmp_path / ".adaptive-research-framework"
    real = tmp_path / "private" if case == "linked-directory" else base
    real.mkdir()
    if real != base:
        base.symlink_to(real, target_is_directory=True)
    real.chmod(0o777 if case == "world-writable" else 0o775)
    record = real / "routing-providers.json"
    if case == "existing-record":
        record.write_text(VALID)
    if case == "linked-record":
        record.symlink_to(tmp_path / "absent")
    prior = real.stat().st_mode
    result = install(tmp_path, "--no-page")
    assert result.returncode != 0 and "STOPPED" in result.stderr
    assert prior == real.stat().st_mode and not (real / "app").exists()
    if case == "existing-record":
        assert record.read_text() == VALID
    if case == "linked-record":
        assert record.is_symlink()


def test_custom_home_created_privately_without_changing_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "parent"
    parent.mkdir()
    base = parent / "data"
    monkeypatch.setenv("ARF_HOME", str(base))
    original = parent.stat().st_mode
    old = os.umask(0o002)
    try:
        home.save_app_port(5001)
    finally:
        os.umask(old)
    assert stat.S_IMODE(base.stat().st_mode) == 0o700
    assert parent.stat().st_mode == original
    base.chmod(0o775)
    app, headers = _app(which=lambda _: None)
    response = _post(app, headers, "/api/routing", VIEW, expect=409)
    assert "0775" in response["error"] and "directory" in response["error"]
    assert stat.S_IMODE(base.stat().st_mode) == 0o775
    assert not (base / "routing-providers.json").exists()


@pytest.mark.parametrize(
    ("issue", "message"),
    [
        ("public-file", "0644"),
        ("bad-json", "malformed"),
        ("duplicate", "malformed"),
        ("hardlink", "links"),
        ("symlink", "links"),
        ("oversize", "1 MiB"),
    ],
)
def test_provider_errors_are_specific_and_never_rewrite_or_disclose_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, issue: str, message: str
) -> None:
    monkeypatch.setenv("ARF_HOME", str(tmp_path))
    tmp_path.chmod(0o700)
    app, headers = _app(which=lambda _: None)
    path = tmp_path / "routing-providers.json"
    payload = {
        "bad-json": "PRIVATE text",
        "duplicate": '{"version":1,"grants":["PRIVATE"],"grants":[]}',
        "oversize": "PRIVATE" * 160000,
    }.get(issue, VALID)
    path.write_text(payload)
    path.chmod(0o644 if issue == "public-file" else 0o600)
    other = tmp_path / "backup"
    if issue == "hardlink":
        other.hardlink_to(path)
    if issue == "symlink":
        path.rename(other)
        path.symlink_to(other)
    result = _post(app, headers, "/api/routing", VIEW, expect=409)
    assert message in result["error"] and "PRIVATE" not in result["error"]
    assert path.read_text() == payload
    assert stat.S_IMODE(path.stat().st_mode) == (0o644 if issue == "public-file" else 0o600)
