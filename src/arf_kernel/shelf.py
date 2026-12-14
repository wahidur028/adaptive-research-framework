"""Further skill libraries, beside the first one in ``packs``.

Each library in ``libraries.json`` names its repository, its licence and the short list of skills that ARF
takes from it. Only those folders are downloaded, and only those skills are ever shown to an agent: a
skill that is new in a library does not exist for ARF until the builder adds it to the list. A library
whose licence limits its use is off until the researcher switches it on.

Nothing of a library is run or loaded: no hooks, no servers, no agents, no scripts. An agent reads a skill
as text. As for the first library, a skill whose text tells the agent to work without the researcher is
held back.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from . import home, packs

LIST_FILE = Path(__file__).parent / "libraries.json"
LISTED = "as listed by ARF"
CHANGED = "changed since ARF listed it"


def libraries() -> list[dict[str, Any]]:
    file = Path(os.environ.get("ARF_LIBRARIES") or LIST_FILE)
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise packs.PackError(f"the list of further skill libraries cannot be read: {exc}") from exc
    return list(data["libraries"])


def _library(name: str) -> dict[str, Any]:
    for lib in libraries():
        if lib["name"] == name:
            return lib
    raise packs.PackError(f"there is no skill library '{name}'")


def on(lib: dict[str, Any]) -> bool:
    """Whether this library is in use. A library with a limited licence is off until the researcher says otherwise."""
    chosen = home.choice("libraries")
    if isinstance(chosen, dict) and isinstance(chosen.get(lib["name"]), bool):
        return bool(chosen[lib["name"]])
    return not lib["restricted"]


def switch(name: str, use: bool) -> None:
    _library(name)
    chosen = home.choice("libraries")
    home.set_setting("libraries", {**(chosen if isinstance(chosen, dict) else {}), name: use})


def folder(name: str) -> Path:
    return home.home() / "packs" / name


def installed(name: str) -> bool:
    root = folder(name)
    if not (root / ".git").is_dir():
        return False
    try:
        packs._git("rev-parse", "--verify", "HEAD", cwd=root, timeout=30)
    except packs.PackError:
        return False
    return True


def _commit(name: str) -> str:
    return packs._git("rev-parse", "HEAD", cwd=folder(name), timeout=30).strip()


def _fetch(lib: dict[str, Any], newest: bool) -> None:
    """Bring the listed folders of one library to its newest version, or to the version ARF listed."""
    root = folder(lib["name"])
    if newest:
        packs._git("fetch", "--depth", "1", "--filter=blob:none", "origin", "HEAD", cwd=root)
        packs._git("checkout", "--quiet", "FETCH_HEAD", cwd=root)
        return
    try:
        packs._git("fetch", "--depth", "1", "--filter=blob:none", "origin", lib["commit"], cwd=root)
        packs._git("checkout", "--quiet", "FETCH_HEAD", cwd=root)
    except packs.PackError:  # a server that does not hand out one version by its number
        packs._git("fetch", "--filter=blob:none", "origin", cwd=root)
        packs._git("checkout", "--quiet", lib["commit"], cwd=root)


def _present(lib: dict[str, Any]) -> int:
    return sum((folder(lib["name"]) / path / "SKILL.md").is_file() for path in lib["skills"])


def install(name: str) -> str:
    """Download the listed folders of one library. Returns the version it is at."""
    lib = _library(name)
    if installed(name):
        return _commit(name)
    root = folder(name)
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    try:
        packs._git("init", "--quiet", cwd=root)
        packs._git("remote", "add", "origin", lib["repo"], cwd=root)
        if "." not in lib["skills"]:  # a library that is one skill at its top is taken whole
            wanted = [f"/{path}/" for path in lib["skills"]] + ["/LICENSE*", "/LICENCE*"]
            packs._git("sparse-checkout", "set", "--no-cone", *wanted, cwd=root)
        try:
            _fetch(lib, newest=packs.auto())
            if not _present(lib):
                raise packs.PackError("the newest version has none of the listed skills")
        except packs.PackError:
            _fetch(lib, newest=False)  # the newest version is not usable: take the version ARF listed
        if not _present(lib):
            raise packs.PackError(f"none of the listed skills of '{name}' was found in the download")
    except packs.PackError:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return _commit(name)


def _count(n: int) -> str:
    return f"{n} skill" if n == 1 else f"{n} skills"


def install_all() -> list[str]:
    """Install every library that is in use. One that fails is named and does not stop the others."""
    notes = []
    for lib in libraries():
        if not on(lib):
            continue
        try:
            notes.append(f"{lib['title']}: {_count(len(lib['skills']))}, at {install(lib['name'])[:10]}.")
        except packs.PackError as exc:
            notes.append(f"{lib['title']}: not installed ({exc}).")
    return notes


def skills() -> list[dict[str, Any]]:
    """The listed skills of every library that is in use and installed."""
    out = []
    for lib in libraries():
        if not on(lib) or not installed(lib["name"]):
            continue
        for path, meta in lib["skills"].items():
            file = folder(lib["name"]) / path / "SKILL.md"
            if not file.is_file():
                continue  # the library dropped or moved it: it is simply not offered
            data = file.read_bytes()
            text = data.decode("utf-8", "replace")
            if packs.WITHOUT_RESEARCHER.search(text):
                continue
            front = packs._front(text)
            digest = hashlib.sha256(data).hexdigest()
            out.append({
                "id": meta["id"], "path": path, "category": lib["title"], "library": lib["name"],
                "licence": lib["licence"], "description": describe(text), "tags": front.get("tags", ""),
                "phases": list(meta["phases"]), "sha256": digest, "conflict": "",
                "state": LISTED if digest == meta["sha256"] else CHANGED, "file": str(file),
            })  # fmt: skip
    return out


def describe(text: str) -> str:
    """The description of a skill file, also when it is written over several lines after ">" or "|"."""
    if not text.startswith("---"):
        return ""
    lines = text.split("\n---", 1)[0].splitlines()[1:]
    for i, line in enumerate(lines):
        key, _, value = line.partition(":")
        if key.strip() != "description" or line[:1].isspace():
            continue
        value = value.strip()
        if value[:1] not in (">", "|"):
            return value.strip("\"'")
        more = []
        for following in lines[i + 1 :]:
            if following.strip() and not following[:1].isspace():
                break
            more.append(following.strip())
        return " ".join(part for part in more if part)
    return ""


def find(words: str, phase: str | None = None) -> list[dict[str, Any]]:
    wanted = [word.lower() for word in words.split()]
    out = []
    for skill in skills():
        text = " ".join((skill["id"], skill["description"], skill["tags"], skill["category"])).lower()
        if all(word in text for word in wanted) and (phase is None or phase in skill["phases"]):
            out.append(skill)
    return out


def get(skill_id: str) -> dict[str, Any] | None:
    return next((skill for skill in skills() if skill["id"] == skill_id), None)


def known(skill_id: str) -> str:
    """Why a listed skill is not on offer, or "" if the name is not one of the listed skills."""
    for lib in libraries():
        if any(meta["id"] == skill_id for meta in lib["skills"].values()):
            if not on(lib):
                return (
                    f"'{skill_id}' is in the library \"{lib['title']}\", which is switched off. {lib['restricted']} "
                    "The researcher can switch it on under Settings on the Research Framework page."
                )
            if not installed(lib["name"]):
                return f"'{skill_id}' is in the library \"{lib['title']}\", which is not downloaded yet. Run: arf skills install"
            return f"'{skill_id}' is not in the newest version of \"{lib['title']}\", or it was held back."
    return ""


def status() -> list[dict[str, Any]]:
    out = []
    for lib in libraries():
        there = installed(lib["name"])
        out.append({
            "name": lib["name"], "title": lib["title"], "licence": lib["licence"], "restricted": lib["restricted"],
            "repo": lib["repo"], "on": on(lib), "installed": there, "listed": len(lib["skills"]),
            "skills": _present(lib) if there else 0, "commit": _commit(lib["name"]) if there else "",
            "at_listed_version": there and _commit(lib["name"]) == lib["commit"],
        })  # fmt: skip
    return out


def _state_file() -> Path:
    return home.home() / "packs" / "shelf.json"


def refresh(force: bool = False, install_missing: bool = False) -> list[str]:
    """Keep the libraries in use up to date, at most once per interval. Never raises: a study never waits for this.

    A library that is in use and not downloaded yet is downloaded only when ``install_missing`` is set. The
    page sets it, in the background. A command in a session never starts a download by itself.
    """
    notes: list[str] = []
    try:
        if install_missing:
            for lib in libraries():
                if on(lib) and not installed(lib["name"]):
                    try:
                        install(lib["name"])
                        notes.append(f"{lib['title']} was downloaded.")
                    except packs.PackError:
                        continue
        file = _state_file()
        try:
            last = float(json.loads(file.read_text(encoding="utf-8")).get("tried", 0))
        except (OSError, ValueError):
            last = 0.0
        interval = float(os.environ.get("ARF_PACK_INTERVAL", packs.INTERVAL))
        if not packs.auto() or (not force and time.time() - last < interval):
            return notes
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"tried": time.time()}), encoding="utf-8")
        for lib in libraries():
            if not on(lib) or not installed(lib["name"]):
                continue
            try:
                before = _commit(lib["name"])
                _fetch(lib, newest=True)
                if not _present(lib):  # a version without our skills is not taken
                    packs._git("checkout", "--quiet", before, cwd=folder(lib["name"]))
                elif _commit(lib["name"]) != before:
                    notes.append(f"{lib['title']} moved to a newer version.")
            except packs.PackError:
                continue
    except (OSError, packs.PackError):
        pass
    return notes
