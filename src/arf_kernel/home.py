"""The list of studies on this computer, so that the researcher never has to find a folder.

It is a convenience only. The project record never depends on it, and every failure here is ignored.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path

from .files import atomic_text, file_updates, windows_name

RECORD = Path(".arf") / "record.db"


def home() -> Path:
    """Where the framework keeps its own files. The name must not start with ``.arf``: the guard refuses that word."""
    return Path(os.environ.get("ARF_HOME") or Path.home() / ".adaptive-research-framework")


def ensure_home() -> Path:
    """Give a new app-data directory private permissions, preserving any existing mode."""
    directory = home()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def _read(name: str) -> dict[str, object]:
    try:
        data = json.loads((home() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(name: str, data: Mapping[str, object]) -> None:
    atomic_text(home() / name, json.dumps(data, indent=1))


def studies() -> Path:
    """Where the folder of a new study is created: the environment, then the settings, then the default."""
    chosen = os.environ.get("ARF_STUDIES") or _read("settings.json").get("studies_dir")
    return Path(str(chosen)) if chosen else Path.home() / "research-studies"


def save_studies(folder: Path) -> None:
    set_setting("studies_dir", str(folder))


def setting(name: str, default: str = "") -> str:
    value = _read("settings.json").get(name)
    return value if isinstance(value, str) else default


def choice(name: str) -> object:
    """A setting that is not one word, such as which libraries are switched on. None if it was never set."""
    return _read("settings.json").get(name)


def set_setting(name: str, value: object) -> None:
    set_settings({name: value})


def set_settings(values: dict[str, object]) -> None:
    with file_updates(ensure_home()):
        _write("settings.json", {**_read("settings.json"), **values})


def app_port() -> int | None:
    """The port of the web page while it runs. The guard reads it. It is not a secret."""
    port = _read("app.json").get("port")
    return port if isinstance(port, int) else None


def save_app_port(port: int | None) -> None:
    try:
        with file_updates(ensure_home()):
            if port is None:
                (home() / "app.json").unlink(missing_ok=True)
            else:
                _write("app.json", {"port": port})
    except OSError:
        pass


def release_app_port(port: int) -> None:
    """Forget the page's port when that page stops, but only if no newer page has written its own port since."""
    try:
        with file_updates(ensure_home()):
            if app_port() == port:
                (home() / "app.json").unlink(missing_ok=True)
    except OSError:
        pass


def _listed() -> list[str]:
    try:
        data = json.loads((home() / "projects.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in data if isinstance(p, str)] if isinstance(data, list) else []


def known() -> list[Path]:
    """Study folders that were used on this computer and still exist, oldest first."""
    hidden = trash()
    return [Path(p) for p in _listed() if p not in hidden and (Path(p) / RECORD).is_file()]


def _save_list(name: str, paths: list[str]) -> None:
    atomic_text(home() / name, json.dumps(paths, indent=1))


def _off_list() -> list[str]:
    try:
        data = json.loads((home() / "removed.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in data if isinstance(p, str)] if isinstance(data, list) else []


def trash() -> dict[str, dict[str, str]]:
    """The paths stay in place during the undo period. CLI discovery cannot untrash one."""
    items = _read("trash.json")
    return {key: value for key, value in items.items() if isinstance(value, dict)}


def move_to_trash(root: Path, entry: dict[str, str]) -> None:
    with file_updates(ensure_home()):
        items = trash()
        if str(root) not in _listed() or str(root) in items:
            raise OSError("Study list changed.")
        items[str(root)] = entry
        _write("trash.json", items)
        _save_list("projects.json", [p for p in _listed() if p != str(root)])


def leave_trash(root: Path, *, restore: bool) -> None:
    with file_updates(ensure_home()):
        path = str(root)
        items = trash()
        if path not in items:
            raise OSError("This study is no longer in Trash.")
        listed = [p for p in _listed() if p != path]
        _save_list("projects.json", [*listed, path] if restore else listed)
        _save_list("removed.json", [p for p in _off_list() if p != path])
        del items[path]
        _write("trash.json", items)


def removed() -> list[Path]:
    """Studies that the researcher took off the list and whose files are still on this computer."""
    return [Path(p) for p in _off_list() if (Path(p) / RECORD).is_file()]


def remember(root: Path) -> None:
    """Put a study on the list. Every arf command in a study folder does this, so a study that is used comes back."""
    try:
        path = str(root.resolve())
        with file_updates(ensure_home()):
            if path in trash():
                return
            off = _off_list()
            if path in off:
                _save_list("removed.json", [p for p in off if p != path])
            listed = _listed()
            if path not in listed:
                _save_list("projects.json", [*listed, path])
    except OSError:
        pass


def forget(root: Path, keep: bool) -> None:
    """Take a study off the list. With ``keep`` its folder still exists, and the study can be put back."""
    path = str(root)
    with file_updates(ensure_home()):
        _save_list("projects.json", [p for p in _listed() if p != path])
        off = [p for p in _off_list() if p != path]
        _save_list("removed.json", [*off, path] if keep else off)


def new_folder(name: str) -> Path:
    """Create an empty folder for a new study, named after it."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-") or "study"
    if os.name == "nt":
        slug = windows_name(slug)
    parent = studies()
    n = 1
    while True:
        folder = parent / (slug if n == 1 else f"{slug}-{n}")
        try:
            if str(folder.resolve()) in trash():
                n += 1
                continue
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            n += 1
