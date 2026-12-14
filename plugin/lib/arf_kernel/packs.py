"""The AI and ML skill library that ARF builds on: pinned, searched, handed out, and checked for updates.

The library is the AI Research Skills Library of Orchestra Research (MIT licence). ARF does not copy
it. It keeps one checkout on this computer and keeps it up to date by itself (owner decision of
1 Dec 2026): about once a day it asks the library's home for a newer version and moves to it. The
researcher does not have to check or confirm, and can turn this off.

What protects a study when the library moves without a person reading it first:
- ``pack.json`` holds the version that ARF was reviewed with. A skill that changed since then, or is
  new, is marked so for the agent and the researcher.
- A skill that tells the agent to work without the researcher is held back, by name and by its text.
- A new version with no skills in it is not taken: the old one stays.
- Each study notes the versions it used. A run on the researcher's machine still needs their yes.

A skill of the library says HOW to do a piece of ML work. ARF's rules say WHEN it may be done.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from . import home

LOCK_FILE = Path(__file__).parent / "pack.json"
EXCLUDED = {
    "autoresearch": "It tells the agent to work without the researcher and never to stop. In ARF the researcher confirms the plan, reviewers accept the work, and a study may stop.",
    "ara-research-manager": "It keeps a second project record after each session. In ARF the kernel keeps the record.",
}
# When a kind of skill is useful: idea (stages 1 and 2), design (3), build (4), run (5), write (last stage), review (reviewers).
PHASES = {
    "21-research-ideation": ["idea"],
    "20-ml-paper-writing": ["write"],
    "22-agent-native-research-artifact": ["review"],
    "11-evaluation": ["design", "run"],
    "13-mlops": ["build", "run"],
}
ALL_PHASES = ("idea", "design", "build", "run", "write", "review")
INTERVAL = 24 * 3600  # how often the system looks for a newer version, in seconds
# Words by which a skill tells the agent to work without the researcher. Tested on the reviewed version of
# the library: only its orchestrator has them.
WITHOUT_RESEARCHER = re.compile(
    r"(do not|don't|never) ask (the )?(user|human|researcher)s? (for )?(permission|confirmation|approval)"
    r"|without (asking|waiting for) (the )?(user|human|researcher)"
    r"|runs? fully autonomous|fully autonomously|\bnever stop\b"
    r"|do not (wait|pause|stop) for (the )?(user|human|researcher)",
    re.I,
)
RISKY_FILES = ("hooks.json", ".mcp.json")


class PackError(Exception):
    """The library could not do what was asked. The message says why."""


def lock() -> dict[str, Any]:
    """The reviewed version: repository, commit, and the hash of every skill file at that commit."""
    data: dict[str, Any] = json.loads(
        Path(os.environ.get("ARF_PACK_LOCK") or LOCK_FILE).read_text(encoding="utf-8")
    )
    return data


def folder() -> Path:
    return home.home() / "packs" / str(lock()["name"])


def _state() -> dict[str, Any]:
    try:
        data = json.loads((home.home() / "packs" / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_state(**changes: Any) -> None:
    file = home.home() / "packs" / "state.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({**_state(), **changes}, indent=1), encoding="utf-8")


def _git(*args: str, cwd: Path | None = None, timeout: int = 900) -> str:
    env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0"}
    try:
        done = subprocess.run(
            ["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PackError(f"git could not run: {exc}") from exc
    if done.returncode != 0:
        raise PackError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "git failed")
    return done.stdout.strip()


def auto() -> bool:
    """True unless the researcher has turned the automatic updates off."""
    return home.setting("skills_updates", "auto") != "manual"


def installed() -> bool:
    """True if a version of the library is checked out. A download that failed half way does not count."""
    if not (folder() / ".git").exists():
        return False
    try:
        _git("rev-parse", "--verify", "-q", "HEAD", cwd=folder(), timeout=30)
    except PackError:
        return False
    return True


def current_commit() -> str:
    return _git("rev-parse", "HEAD", cwd=folder())


def _checkout(target: str) -> None:
    here = folder()
    if not installed():
        shutil.rmtree(here, ignore_errors=True)  # also the rest of a download that failed
        here.mkdir(parents=True, exist_ok=True)
        _git("init", "-q", cwd=here)
        _git("remote", "add", "origin", str(lock()["repo"]), cwd=here)
    try:
        _git("fetch", "-q", "--depth", "1", "origin", target, cwd=here)
        _git("checkout", "-q", "--detach", "FETCH_HEAD", cwd=here)
    except PackError:  # a server that does not give out one commit by its name: get the history and pick it
        _git("fetch", "-q", "origin", cwd=here)
        _git("checkout", "-q", "--detach", target if target != "HEAD" else "FETCH_HEAD", cwd=here)


def install() -> str:
    """Get the library: the newest version, or the reviewed one if the automatic updates are off. Returns its commit."""
    try:
        _checkout("HEAD" if auto() else str(lock()["commit"]))
        if not _scan(folder()):
            _checkout(str(lock()["commit"]))  # the newest version is broken: take the reviewed one
    except PackError as exc:
        if not installed():
            shutil.rmtree(folder(), ignore_errors=True)
        raise PackError(
            f"the skill library could not be downloaded ({exc}). Is the internet there? Try again later."
        ) from exc
    _save_state(newer=False, tried=time.time())
    return current_commit()


def _front(text: str) -> dict[str, str]:
    """The name, description and tags of a skill file. Only these three lines are read."""
    out: dict[str, str] = {}
    if text.startswith("---"):
        for line in text.split("\n---", 1)[0].splitlines()[1:]:
            key, _, value = line.partition(":")
            if key.strip() in ("name", "description", "tags"):
                out[key.strip()] = value.strip().strip("[]\"'")
    return out


def _scan(root: Path) -> list[dict[str, Any]]:
    found = []
    for file in sorted(root.rglob("SKILL.md")):
        relative = file.parent.relative_to(root)
        if ".git" in relative.parts or not relative.parts:
            continue
        data = file.read_bytes()
        text = data.decode("utf-8", "replace")
        front = _front(text)
        category = relative.parts[0]
        against = WITHOUT_RESEARCHER.search(text)
        found.append({
            "conflict": against.group(0) if against else "",
            "id": front.get("name") or relative.name, "path": str(relative), "category": category,
            "description": front.get("description", ""), "tags": front.get("tags", ""),
            "phases": PHASES.get(category, ["design", "build", "run"]), "sha256": hashlib.sha256(data).hexdigest(),
        })  # fmt: skip
    return found


def skills(excluded: bool = False) -> list[dict[str, Any]]:
    """The skills of the installed library, each marked reviewed, changed or new.

    Left out: the skills excluded by name, and every skill whose text tells the agent to work without the researcher.
    """
    if not installed():
        return []
    reviewed = lock()["skills"]
    out = []
    for skill in _scan(folder()):
        if (skill["id"] in EXCLUDED or skill["conflict"]) and not excluded:
            continue
        known = reviewed.get(skill["id"])
        skill["state"] = (
            "new, not reviewed by ARF" if known is None
            else "reviewed" if known["sha256"] == skill["sha256"]
            else "changed since ARF reviewed it"
        )  # fmt: skip
        out.append(skill)
    return out


def find(words: str, phase: str | None = None) -> list[dict[str, Any]]:
    wanted = [word.lower() for word in words.split()]
    out = []
    for skill in skills():
        text = " ".join((skill["id"], skill["description"], skill["tags"], skill["category"])).lower()
        if all(word in text for word in wanted) and (phase is None or phase in skill["phases"]):
            out.append(skill)
    return out


def show(skill_id: str) -> Path:
    """The file of one skill, for the agent to read. A skill that fights ARF's rules is refused."""
    if skill_id in EXCLUDED:
        raise PackError(f"'{skill_id}' is not used inside ARF. {EXCLUDED[skill_id]}")
    for skill in skills(excluded=True):
        if skill["id"] == skill_id and skill["conflict"]:
            raise PackError(
                f"'{skill_id}' is held back: it tells the agent to work without the researcher (\"{skill['conflict']}\"). "
                "In ARF the researcher confirms the plan and allows each run."
            )
        if skill["id"] == skill_id:
            return folder() / str(skill["path"]) / "SKILL.md"
    raise PackError(
        f"there is no skill '{skill_id}' in the library. Look for one with: arf skills find WORDS"
    )


def check(timeout: int = 60) -> dict[str, Any]:
    """Ask the library's home whether there is a newer version. Changes nothing but the note of what was seen."""
    if not installed():
        return {"newer": None, "note": "the library is not installed. Get it with: arf skills install"}
    try:
        remote = _git("ls-remote", str(lock()["repo"]), "HEAD", timeout=timeout).split()[0]
    except (PackError, IndexError) as exc:
        return {"newer": None, "note": f"could not reach the library's home: {exc}"}
    newer = remote != current_commit()
    _save_state(remote=remote, newer=newer, checked=time.strftime("%Y-%m-%d %H:%M"))
    return {
        "newer": newer,
        "remote": remote,
        "note": "a newer version exists" if newer else "this is the newest version",
    }


def status() -> dict[str, Any]:
    """What is installed and what the last check saw. Never uses the network."""
    reviewed = lock()
    if not installed():
        return {
            "installed": False,
            "version": reviewed["version"],
            "reviewed_commit": reviewed["commit"],
            "newer": None,
        }
    listed, commit, state = skills(), current_commit(), _state()
    return {
        "installed": True, "commit": commit, "reviewed_commit": reviewed["commit"], "version": reviewed["version"],
        "at_reviewed_version": commit == reviewed["commit"], "skills": len(listed),
        "changed": sorted(s["id"] for s in listed if s["state"].startswith("changed")),
        "new": sorted(s["id"] for s in listed if s["state"].startswith("new")),
        "newer": bool(state.get("newer")) and state.get("remote") != commit, "checked": state.get("checked", ""),
        "adapted_changed": adapted_drift(), "updates": "auto" if auto() else "manual",
        "last_update": state.get("last_update"), "note": state.get("note", ""),
        "held_back": sorted(s["id"] for s in skills(excluded=True) if s["conflict"] and s["id"] not in EXCLUDED),
    }  # fmt: skip


def adapted_drift() -> list[str]:
    """The parts of ARF that were adapted from library files which differ now from the reviewed version."""
    out = []
    for part, sources in lock().get("adapted", {}).items():
        for source in sources:
            file = folder() / source["path"]
            if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != source["sha256"]:
                out.append(part)
                break
    return out


def update() -> dict[str, Any]:
    """Move to the newest version of the library and say what changed. The researcher decides to do this."""
    if not installed():
        raise PackError("the library is not installed. Get it with: arf skills install")
    before = {skill["id"]: skill["sha256"] for skill in skills(excluded=True)}
    old = current_commit()
    _checkout("HEAD")
    if not _scan(folder()):  # a version with no skills in it is broken: go back
        _git("checkout", "-q", "--detach", old, cwd=folder())
        _save_state(
            note=f"A newer version was found on {time.strftime('%Y-%m-%d')}, but it had no skills in it. The old version was kept."
        )
        raise PackError("the newer version has no skills in it. The old version was kept.")
    after = {skill["id"]: skill["sha256"] for skill in skills(excluded=True)}
    risky = sorted(
        str(p.relative_to(folder()))
        for name in RISKY_FILES
        for p in folder().rglob(name)
        if ".git" not in p.parts
    )
    report = {
        "when": time.strftime("%Y-%m-%d %H:%M"), "from": old, "to": current_commit(),
        "changed": sorted(key for key in after if key in before and before[key] != after[key]),
        "new": sorted(key for key in after if key not in before),
        "removed": sorted(key for key in before if key not in after),
        "adapted_changed": adapted_drift(),
        "warnings": [f"The new version contains hooks or servers ({', '.join(risky)}). ARF does not load them."] if risky else [],
    }  # fmt: skip
    _save_state(newer=False, remote=report["to"], last_update=report, note="")
    return report


def refresh(force: bool = False) -> dict[str, Any] | None:
    """Keep the library up to date without anyone asking. Returns the report if it moved, else None. Never raises.

    It looks about once a day (``force`` looks now). It does nothing when the researcher has turned the
    automatic updates off, when the library is not installed, or while another program is updating.
    """
    try:
        interval = int(os.environ.get("ARF_PACK_INTERVAL", INTERVAL))
        if (
            not auto()
            or not installed()
            or (not force and time.time() - float(_state().get("tried", 0)) < interval)
        ):
            return None
        guard = home.home() / "packs" / "updating.lock"
        if guard.exists() and time.time() - guard.stat().st_mtime > 900:
            guard.unlink(missing_ok=True)  # left behind by a program that died
        try:
            os.close(os.open(guard, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            return None
        try:
            _save_state(tried=time.time())
            return update() if check(timeout=15)["newer"] else None
        finally:
            guard.unlink(missing_ok=True)
    except (PackError, OSError, ValueError):
        return None


def build_lock(
    checkout: Path, repo: str, version: str, date: str, adapted: dict[str, list[str]] | None = None
) -> dict[str, Any]:
    """Make the lock for a checkout of the library. Used by the builder when a version has been reviewed."""
    found = _scan(checkout)
    return {
        "name": "ai-research-skills", "repo": repo, "version": version, "date": date, "licence": "MIT",
        "commit": _git("rev-parse", "HEAD", cwd=checkout),
        "excluded": {key: reason for key, reason in EXCLUDED.items() if any(s["id"] == key for s in found)},
        "skills": {s["id"]: {"path": s["path"], "sha256": s["sha256"]} for s in found},
        "adapted": {
            part: [{"path": path, "sha256": hashlib.sha256((checkout / path).read_bytes()).hexdigest()} for path in paths]
            for part, paths in (adapted or {}).items()
        },
    }  # fmt: skip
