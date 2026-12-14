"""Linux Codex setup and the transition from no executable to a guarded study."""

import hashlib
import io
import shutil
import sys
import tarfile
import time
from pathlib import Path

import pytest
from test_assistants import FAKES, LAUNCHER, _idle
from test_web import HOST, _app, _get, _post, _study

from arf_kernel import codex_host, codex_install, home
from arf_kernel.codex_tools import StudyTools


@pytest.fixture
def bundle(monkeypatch: pytest.MonkeyPatch) -> tuple[bytes, codex_install.Bundle]:
    monkeypatch.setattr(codex_host, "_known_paths", lambda: iter(()))
    monkeypatch.setattr(codex_host, "target", lambda: "x86_64-unknown-linux-musl")
    monkeypatch.setattr(codex_host, "RELEASE", "0.172.0")
    monkeypatch.setenv("FAKE_ARF", str(LAUNCHER))
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        archive.add(FAKES / "codex", arcname="bin/codex")
    payload = stream.getvalue()
    pinned = codex_install.Bundle(len(payload), hashlib.sha256(payload).hexdigest())
    target = codex_host.target()
    assert target
    monkeypatch.setitem(codex_install.BUNDLES, target, pinned)
    return payload, pinned


@pytest.mark.skipif(sys.platform != "linux", reason="automatic setup uses the native Linux package")
def test_setup_unlocks_models_and_study_turns_without_switching_accounts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bundle: tuple[bytes, codex_install.Bundle]
) -> None:
    payload, _ = bundle
    requests: list[str] = []

    def download(url: str, *, timeout: int) -> io.BytesIO:
        requests.append(url)
        return io.BytesIO(payload)

    monkeypatch.setattr(codex_install, "urlopen", download)
    home.set_settings({"assistant": "codex", "model": "sonnet"})
    kernel = _study(tmp_path)
    head = kernel.store.head().hash
    app, headers = _app(which=lambda _: None)
    catalog = "/api/models?assistant=codex"
    setup = "/api/codex/setup"
    unavailable = _get(app, headers, catalog)
    assert not unavailable["available"] and unavailable["can_setup"]
    assert "Set up Codex" in unavailable["issue"]
    _post(app, headers, "/api/chat/send", {"path": str(tmp_path), "text": "Start."})
    assert "Set up Codex" in _idle(app.chats, str(tmp_path))["entries"][-1]["text"]
    assert app.handle("POST", setup, HOST, b"{}")[0] == 401
    _post(app, {**headers, "Origin": "https://elsewhere.example"}, setup, {}, expect=403)
    assert not requests

    started = _post(app, headers, setup, {})
    assert started["state"] == "installing"
    _post(app, headers, setup, {})
    end = time.monotonic() + 10
    while (status := _get(app, headers, setup))["state"] == "installing" and time.monotonic() < end:
        time.sleep(0.02)
    assert status["state"] == "ready", status
    assert len(requests) == 1
    assert [row[0] for row in _get(app, headers, catalog)["options"]] == [
        "",
        "codex-test-one",
        "codex-test-two",
    ]
    _post(app, headers, "/api/settings", {"assistant": "codex", "model": "codex-test-two"})
    _post(app, headers, "/api/chat/send", {"path": str(tmp_path), "text": "Start again."})
    assert (
        "codex-test-two research-lead-thread started"
        in _idle(app.chats, str(tmp_path))["entries"][-1]["text"]
    )
    assert {row["id"]: row["state"] for row in app.checks()}["codex"] == "ok"
    assert home.setting("model") == "sonnet"
    assert kernel.store.head().hash == head and kernel.store.verify().ok
    allowed, note = StudyTools(tmp_path, "research-lead").call("arf_command", {"args": ["codex", "login"]})
    assert not allowed and "Only the researcher" in note


def test_failed_integrity_check_leaves_no_active_install(
    monkeypatch: pytest.MonkeyPatch, bundle: tuple[bytes, codex_install.Bundle]
) -> None:
    payload, _ = bundle
    invalid = b"x" + payload[1:]
    monkeypatch.setattr(codex_install, "urlopen", lambda *_args, **_kwargs: io.BytesIO(invalid))
    with pytest.raises(codex_install.InstallError, match="integrity check"):
        codex_install.install(lambda _: None)
    assert not (codex_host.folder() / "active").exists()
    assert not list(codex_host.folder().glob(".install-*"))


def test_unpack_refuses_paths_outside_the_runtime(tmp_path: Path) -> None:
    file = tmp_path / "bad.tar.gz"
    with tarfile.open(file, "w:gz") as archive:
        item = tarfile.TarInfo("../outside")
        item.size = 1
        archive.addfile(item, io.BytesIO(b"x"))
    with pytest.raises(codex_install.InstallError, match="invalid file"):
        codex_install._unpack(file, tmp_path / "runtime")
    assert not (tmp_path / "outside").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux desktop PATH handling")
def test_remembered_npm_launcher_works_without_its_terminal_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = tmp_path / "tools with spaces"
    custom.mkdir()
    node_bin = tmp_path / "node"
    node_bin.mkdir()
    (node_bin / "node").symlink_to(sys.executable)
    launcher = custom / "codex"
    script = (FAKES / "codex").read_text(encoding="utf-8")
    launcher.write_text(script.replace("#!/usr/bin/env python3", "#!/usr/bin/env node", 1), encoding="utf-8")
    launcher.chmod(0o700)
    monkeypatch.setenv("PATH", f"{custom}:{node_bin}")
    codex_host.remember()
    assert shutil.which("codex") == str(launcher)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    app, headers = _app(which=lambda _: None)
    catalog = _get(app, headers, "/api/models?assistant=codex")
    assert catalog["available"] and catalog["live"]
