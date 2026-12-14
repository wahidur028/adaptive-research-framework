"""Read one reviewed set of skill documents by revision and digest."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from . import home, packs
from .files import atomic_text

CATALOG = Path(__file__).with_name("skill_sources.json")
TEXT_LIMIT = 128 * 1024


def _catalog() -> dict[str, Any]:
    return dict(json.loads(CATALOG.read_text(encoding="utf-8")))


def lookup(skill_id: str) -> dict[str, Any] | None:
    data = _catalog()
    sources = {row["id"]: row for row in data["sources"]}
    for row in data["skills"]:
        if row["id"] == skill_id:
            return {**row, "origin": sources[row["source"]]}
    return None


def source_on(name: str) -> bool:
    return home.setting("skill_source_" + name, "on") == "on"


def switch_source(name: str, on: bool) -> None:
    if not any(row["id"] == name and row["kind"] == "github" for row in _catalog()["sources"]):
        raise packs.PackError("Choose a skill source from the catalog.")
    home.set_setting("skill_source_" + name, "on" if on else "off")


def selected(skill_id: str) -> bool:
    return home.setting("skill_selected_" + skill_id) == "on"


def _folder(skill: dict[str, Any]) -> Path:
    return home.home() / "skill-text" / str(skill["id"]) / str(skill["origin"]["revision"])


def _matches(path: Path, digest: str) -> bool:
    try:
        with path.open("rb") as stream:
            data = stream.read(TEXT_LIMIT + 1)
        return len(data) <= TEXT_LIMIT and hashlib.sha256(data).hexdigest() == digest
    except OSError:
        return False


def _cached(skill: dict[str, Any]) -> bool:
    folder = _folder(skill)
    return all(_matches(folder / path, digest) for path, digest in skill["files"].items())


def status() -> dict[str, Any]:
    data = _catalog()
    sources = {row["id"]: row for row in data["sources"]}
    return {
        "sources": [{**row, "on": source_on(key)} for key, row in sources.items()],
        "skills": [
            {
                **row,
                "origin": sources[row["source"]],
                "cached": _cached({**row, "origin": sources[row["source"]]}),
                "on": source_on(row["source"]),
                "selected": selected(row["id"]),
            }
            for row in data["skills"]
        ],
    }


def _read_text(url: str, digest: str) -> str:
    request = Request(url, headers={"Accept": "text/plain", "User-Agent": "Adaptive Research Framework"})
    try:
        with urlopen(request, timeout=12) as response:
            dest = urlsplit(response.geturl())
            if dest.scheme != "https" or dest.hostname != "raw.githubusercontent.com":
                raise packs.PackError("The skill source redirected outside its approved host.")
            data: bytes = response.read(TEXT_LIMIT + 1)
        if len(data) > TEXT_LIMIT or hashlib.sha256(data).hexdigest() != digest:
            raise packs.PackError("The downloaded text differs from the reviewed copy.")
        return data.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise packs.PackError(f"The text could not be downloaded: {exc}") from exc


def download(skill: dict[str, Any]) -> Path:
    if not source_on(skill["source"]):
        raise packs.PackError("This skill source is switched off.")
    origin = skill["origin"]
    folder = _folder(skill)
    for path, digest in skill["files"].items():
        relative = PurePosixPath(path)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or (relative.suffix.lower() not in (".md", ".txt") and not relative.name.startswith("LICENSE"))
        ):
            raise packs.PackError("The catalog can cache reviewed text documents only.")
        local = folder / path
        if _matches(local, digest):
            continue
        url = f"https://raw.githubusercontent.com/{origin['repo']}/{origin['revision']}/{quote(path)}"
        text = _read_text(url, digest)
        if not source_on(skill["source"]):
            raise packs.PackError("This skill source was switched off while downloading.")
        try:
            atomic_text(local, text)
        except OSError as exc:
            raise packs.PackError(f"The reviewed text could not be saved: {exc}") from exc
    if not source_on(skill["source"]):
        raise packs.PackError("This skill source was switched off while downloading.")
    if not _cached(skill):
        raise packs.PackError("The reviewed text files could not be verified in the local cache.")
    return folder / str(skill["entry"])


def choose(skill_id: str, action: str) -> None:
    skill = lookup(skill_id)
    if skill is None or action not in ("download", "install", "off"):
        raise packs.PackError("Choose one skill and an action from the catalog.")
    if action == "off":
        home.set_setting("skill_selected_" + skill_id, "off")
        return
    download(skill)
    if action == "install":
        if not source_on(skill["source"]):
            raise packs.PackError("This skill source is switched off.")
        home.set_setting("skill_selected_" + skill_id, "on")
