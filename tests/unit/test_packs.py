"""The AI and ML skill library: pinned, routed, and checked for updates (owner decision of 1 Dec 2026).

The tests build a small stand-in for the upstream repository with git, so they need no network.
Written before the code.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_guard import _bash
from test_kernel import _through

from arf_kernel import home, packs
from arf_kernel.kernel import Kernel

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]
pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")

SKILL = "---\nname: {name}\ndescription: {text}\ntags: [{tags}]\n---\n# {name}\n\n{text}\n"


def _git(folder: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def _put(upstream: Path, path: str, name: str, text: str, tags: str = "ML") -> None:
    (upstream / path).mkdir(parents=True, exist_ok=True)
    (upstream / path / "SKILL.md").write_text(SKILL.format(name=name, text=text, tags=tags), encoding="utf-8")


@pytest.fixture
def upstream(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A small upstream repository at its first commit, and a lock file that pins that commit."""
    up = tmp_path / "upstream"
    up.mkdir()
    _git(up, "init", "-q", "-b", "main")
    _put(up, "0-autoresearch-skill", "autoresearch", "Runs research fully on its own. Never stop.")
    _put(up, "03-fine-tuning/peft", "peft", "Fine-tune large models with LoRA adapters.", "Fine-Tuning, LoRA")
    _put(
        up,
        "11-evaluation/lm-evaluation-harness",
        "lm-evaluation-harness",
        "Benchmark language models on standard tasks.",
        "Evaluation",
    )
    _put(
        up,
        "20-ml-paper-writing/ml-paper-writing",
        "ml-paper-writing",
        "Write a paper for an ML conference.",
        "Writing",
    )
    _git(up, "add", "-A")
    _git(up, "commit", "-q", "-m", "one")
    lock = packs.build_lock(up, repo=str(up), version="1.0.0", date="2026-06-15")
    (tmp_path / "lock.json").write_text(json.dumps(lock), encoding="utf-8")
    monkeypatch.setenv("ARF_PACK_LOCK", str(tmp_path / "lock.json"))
    home.set_setting(
        "skills_updates", "manual"
    )  # this file tests the library with automatic updates turned off
    return up


def _second_version(up: Path) -> str:
    _put(
        up,
        "03-fine-tuning/peft",
        "peft",
        "Fine-tune large models with LoRA and DoRA adapters.",
        "Fine-Tuning, LoRA",
    )
    _put(up, "13-mlops/weights-and-biases", "weights-and-biases", "Track experiments.", "MLOps")
    (up / "hooks").mkdir()
    (up / "hooks" / "hooks.json").write_text("{}", encoding="utf-8")
    _git(up, "add", "-A")
    _git(up, "commit", "-q", "-m", "two")
    return _git(up, "rev-parse", "HEAD")


def test_the_lock_pins_a_commit_and_the_hash_of_every_skill(upstream: Path) -> None:
    lock = packs.lock()
    assert lock["commit"] == _git(upstream, "rev-parse", "HEAD") and len(lock["commit"]) == 40
    assert set(lock["skills"]) == {"autoresearch", "peft", "lm-evaluation-harness", "ml-paper-writing"}
    assert "autoresearch" in lock["excluded"] and len(lock["skills"]["peft"]["sha256"]) == 64


def test_install_gets_exactly_the_pinned_version(upstream: Path) -> None:
    newer = _second_version(upstream)
    assert not packs.installed()
    packs.install()
    assert packs.installed() and packs.current_commit() == packs.lock()["commit"] != newer
    listed = {s["id"]: s for s in packs.skills()}
    assert listed["peft"]["state"] == "reviewed" and "weights-and-biases" not in listed


def test_skills_are_found_by_words_and_by_phase(upstream: Path) -> None:
    packs.install()
    assert [s["id"] for s in packs.find("LoRA fine-tuning")] == ["peft"]
    assert [s["id"] for s in packs.find("", phase="write")] == ["ml-paper-writing"]
    assert "autoresearch" not in [s["id"] for s in packs.find("research")]  # never offered
    assert packs.show("peft").name == "SKILL.md"


def test_the_orchestrator_that_works_without_the_researcher_is_never_handed_out(upstream: Path) -> None:
    packs.install()
    with pytest.raises(packs.PackError, match="without the researcher"):
        packs.show("autoresearch")
    with pytest.raises(packs.PackError, match="no skill"):
        packs.show("../../etc/passwd")


def test_a_check_sees_a_newer_version_and_says_what_changed(upstream: Path) -> None:
    packs.install()
    assert packs.check()["newer"] is False
    newer = _second_version(upstream)
    seen = packs.check()
    assert seen["newer"] is True and seen["remote"] == newer
    assert packs.status()["newer"] is True  # remembered, so that the page can show it without the network


def test_an_update_moves_to_the_new_version_and_marks_what_was_not_reviewed(upstream: Path) -> None:
    packs.install()
    newer = _second_version(upstream)
    report = packs.update()
    assert packs.current_commit() == newer
    assert report["changed"] == ["peft"] and report["new"] == ["weights-and-biases"] and report["warnings"]
    listed = {s["id"]: s["state"] for s in packs.skills()}
    assert listed == {"peft": "changed since ARF reviewed it", "weights-and-biases": "new, not reviewed by ARF",
                      "lm-evaluation-harness": "reviewed", "ml-paper-writing": "reviewed"}  # fmt: skip
    with pytest.raises(packs.PackError):
        packs.show("autoresearch")  # still excluded after an update


def test_without_the_network_a_check_says_so_and_changes_nothing(
    upstream: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    packs.install()
    shutil.rmtree(upstream)
    seen = packs.check()
    assert seen["newer"] is None and "could not" in seen["note"]
    assert packs.current_commit() == packs.lock()["commit"]


def test_the_command_line_lists_shows_and_records_the_use_in_the_study(
    upstream: Path, tmp_path: Path
) -> None:
    packs.install()
    study = tmp_path / "study"
    study.mkdir()
    _through(study, 0)
    found = subprocess.run(
        [*ARF, "skills", "find", "LoRA"], cwd=study, capture_output=True, text=True, check=False
    )
    assert found.returncode == 0 and "peft" in found.stdout
    shown = subprocess.run(
        [*ARF, "--as", "coding-team", "skills", "show", "peft"],
        cwd=study,
        capture_output=True,
        text=True,
        check=False,
    )
    assert shown.returncode == 0 and "SKILL.md" in shown.stdout and "ARF's rules come first" in shown.stdout
    used = Kernel.open(study).state().skills_used
    assert used["peft"]["commit"] == packs.lock()["commit"]
    refused = subprocess.run(
        [*ARF, "skills", "show", "autoresearch"], cwd=study, capture_output=True, text=True, check=False
    )
    assert refused.returncode == 1 and "without the researcher" in refused.stderr


def test_only_the_researcher_updates_the_library(upstream: Path, tmp_path: Path) -> None:
    packs.install()
    study = tmp_path / "study"
    study.mkdir()
    _through(study, 0)
    assert _bash(study, "arf skills update") == "deny"
    assert _bash(study, "arf skills find LoRA") == "allow" and _bash(study, "arf skills show peft") == "allow"
    out = subprocess.run(
        [*ARF, "skills", "update"], cwd=study, input="", capture_output=True, text=True, check=False
    )
    assert out.returncode == 1 and packs.current_commit() == packs.lock()["commit"]


def test_the_shipped_lock_is_complete_and_names_what_we_adapted() -> None:
    import os

    os.environ.pop("ARF_PACK_LOCK", None)
    lock = packs.lock()
    assert (
        lock["repo"].startswith("https://github.com/")
        and len(lock["commit"]) == 40
        and lock["licence"] == "MIT"
    )
    assert len(lock["skills"]) >= 90 and set(lock["excluded"]) == {"autoresearch", "ara-research-manager"}
    assert {"claims.py", "reviewers"} <= set(lock["adapted"])
    assert all(len(item["sha256"]) == 64 for group in lock["adapted"].values() for item in group)


def test_the_home_folder_of_the_library_is_not_inside_a_study(upstream: Path) -> None:
    assert home.home() in packs.folder().parents


def test_a_failed_download_leaves_nothing_half_done(upstream: Path) -> None:
    shutil.rmtree(upstream)  # the library's home cannot be reached
    with pytest.raises(packs.PackError):
        packs.install()
    assert not packs.installed() and packs.status()["installed"] is False
    out = subprocess.run([*ARF, "skills", "status"], capture_output=True, text=True, check=False)
    assert out.returncode == 0 and "not installed" in out.stdout
