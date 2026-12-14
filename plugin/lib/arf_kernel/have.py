"""What is on this computer already: Python packages and downloaded models.

The owner's instruction of 2 December 2026: before the system downloads a package or a model, it checks
whether that package or model is there already. If it is, nothing is downloaded; only an upgrade is.

Two uses. The team asks with ``arf have NAME``. And when the team reserves a run, the command line reads
the command: an install of packages that are all there, or a download of a model that is there, is refused
with the reason. This reads the computer and a command line. It runs nothing but a Python that prints its
installed packages, and it changes nothing.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

LIST_PACKAGES = (
    "import importlib.metadata as m, json; "
    "print(json.dumps({d.metadata['Name']: d.version for d in m.distributions() if d.metadata['Name']}))"
)
ENDS = (";", "&&", "||", "|", "&")
# pip options that take a value. A value is not a package name.
WITH_VALUE = {"-r", "--requirement", "-c", "--constraint", "-i", "--index-url", "--extra-index-url", "-f",
              "--find-links", "-t", "--target", "--prefix", "--root", "--python", "--platform", "--cache-dir",
              "--progress-bar", "--only-binary", "--no-binary", "--implementation", "--abi", "--python-version",
              "--src", "--upgrade-strategy", "--config-settings", "--global-option", "--report", "--log",
              "--trusted-host", "--proxy", "--retries", "--timeout", "--exists-action", "--cert", "--client-cert"}  # fmt: skip
# With one of these the team asks for more than "make sure it is there": the check does not stand in the way.
ON_PURPOSE = {"-U", "--upgrade", "--force-reinstall", "--ignore-installed", "-I", "-t", "--target", "--prefix",
              "--root", "-e", "--editable", "--force-download", "--revision", "--cache-dir", "--local-dir"}  # fmt: skip
REQUIREMENT = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?((?:\s*,?\s*(?:===|==|>=|<=|!=|~=|>|<)\s*[A-Za-z0-9.*+!_-]+)*)$"
)


def name_of(package: str) -> str:
    """A package name as pip compares it: lower case, with one dash for every run of dash, dot or underscore."""
    return re.sub(r"[-_.]+", "-", package).lower()


def _default_python() -> str:
    # The Windows python3 command may only open the Microsoft Store.
    return sys.executable if os.name == "nt" else shutil.which("python3") or sys.executable


def _tool(token: str) -> str:
    name = Path(token).name
    return name.casefold().removesuffix(".exe") if os.name == "nt" else name


def python_for(tokens: list[str], folder: Path) -> str | None:
    """The Python that this install would use. None means: the command names one that is not there yet."""
    for token in tokens:
        if not re.fullmatch(r"(pip|python)[0-9.]*", _tool(token)):
            continue
        if "/" in token or (os.name == "nt" and "\\" in token):
            python = (folder / token).parent / ("python.exe" if os.name == "nt" else "python")
            return str(python) if python.is_file() else None
        break
    return _default_python()


def installed(python: str) -> dict[str, str] | None:
    """Every installed package of one Python, by compared name. None if that Python could not be asked."""
    try:
        if os.name == "nt":
            # This happens before job approval. Read venv metadata without running a supplied executable.
            executable = Path(python)
            if executable == Path(sys.executable):
                packages = importlib.metadata.distributions()
            else:
                folder = executable.parent
                if folder.name.casefold() == "scripts":
                    folder = folder.parent
                site = folder / "Lib" / "site-packages"
                if not site.is_dir() or not executable.is_file():
                    return None
                packages = importlib.metadata.distributions(path=[str(site)])
            return {
                name_of(name): package.version
                for package in packages
                if (name := package.metadata.get("Name"))
            }
        done = subprocess.run(
            [python, "-c", LIST_PACKAGES], capture_output=True, encoding="utf-8", timeout=30, check=False
        )
        found = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not isinstance(found, dict):
        return None
    return {name_of(str(name)): str(version) for name, version in found.items()}


def _release(version: str) -> tuple[int, ...] | None:
    found = re.fullmatch(r"v?(\d+(?:\.\d+)*)", version.strip())
    return tuple(int(part) for part in found.group(1).split(".")) if found else None


def fits(version: str, wanted: str) -> bool | None:
    """Whether an installed version meets a requirement such as ">=2.1,<3". None means: it cannot be told here."""
    have = _release(version)
    for clause in re.findall(r"(===|==|>=|<=|!=|~=|>|<)\s*([A-Za-z0-9.*+!_-]+)", wanted):
        operator, number = clause
        want = _release(number)
        if have is None or want is None or operator in ("~=", "==="):
            return None
        size = max(len(have), len(want))
        a, b = have + (0,) * (size - len(have)), want + (0,) * (size - len(want))
        good = {"==": a == b, "!=": a != b, ">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[operator]
        if not good:
            return False
    return True


def _segments(command: str) -> list[list[str]]:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return []
    out: list[list[str]] = [[]]
    for token in tokens:
        if token in ENDS:
            out.append([])
        else:
            out[-1].append(token)
    return [segment for segment in out if segment]


def _pip_arguments(segment: list[str]) -> list[str] | None:
    """The words after "pip install" in one part of a command, or None if this part is no pip install.

    pip must be the program of this part: "echo pip install x" installs nothing.
    """
    words = list(segment)
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words.pop(0)  # a setting in front of the program, such as PIP_NO_CACHE_DIR=1
    names = [_tool(token) for token in words]
    if names[:1] == ["uv"]:
        words, names = words[1:], names[1:]
    if len(names) >= 2 and re.fullmatch(r"pip[0-9.]*", names[0]) and names[1] == "install":
        return words[2:]
    if (
        len(names) >= 4
        and re.fullmatch(r"python[0-9.]*", names[0])
        and names[1:4] == ["-m", "pip", "install"]
    ):
        return words[4:]
    return None


def _requirements(arguments: list[str], folder: Path) -> tuple[list[tuple[str, str]], bool]:
    """The (package, version wish) pairs of a pip install, and whether something in it could not be read."""
    wanted: list[tuple[str, str]] = []
    unclear = False
    skip = ""
    for word in arguments:
        if skip:
            if skip in ("-r", "--requirement"):
                try:
                    lines = (folder / word).read_text(encoding="utf-8").splitlines()
                except OSError:
                    lines, unclear = [], True
                for line in lines:
                    line = line.split(" #")[0].split(";")[0].strip()
                    if not line or line.startswith("#"):
                        continue
                    found = REQUIREMENT.match(line)
                    if found:
                        wanted.append((found.group(1), found.group(3) or ""))
                    else:
                        unclear = True
            skip = ""
        elif word in WITH_VALUE:
            skip = word
        elif word.startswith("-"):
            continue
        else:
            found = REQUIREMENT.match(word)
            if found and "/" not in word and not word.endswith((".whl", ".gz", ".zip")):
                wanted.append((found.group(1), found.group(3) or ""))
            else:
                unclear = True
    return wanted, unclear


def hub_folder() -> Path:
    """Where the Hugging Face libraries keep downloaded models and datasets."""
    for name in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):
        if os.environ.get(name):
            return Path(os.environ[name])
    home = os.environ.get("HF_HOME")
    return Path(home) / "hub" if home else Path.home() / ".cache" / "huggingface" / "hub"


def _size(folder: Path) -> int:
    total = 0
    try:
        for file in folder.rglob("*"):
            if file.is_file() and not file.is_symlink():
                total += file.stat().st_size
    except OSError:
        pass
    return total


def models() -> list[dict[str, Any]]:
    """The models and datasets that are downloaded on this computer, as far as two usual places show them."""
    out: list[dict[str, Any]] = []
    try:
        entries = sorted(hub_folder().iterdir())
    except OSError:
        entries = []
    for entry in entries:
        found = re.fullmatch(r"(models|datasets)--(.+)", entry.name)
        if not found or not entry.is_dir():
            continue
        snapshots = [p for p in (entry / "snapshots").glob("*") if p.is_dir()]
        if not snapshots:
            continue
        partial = any((entry / "blobs").glob("*.incomplete"))
        files = sorted(
            {
                f.relative_to(s).as_posix()
                for s in snapshots
                for f in s.rglob("*")
                if f.is_file() or f.is_symlink()
            }
        )
        out.append({"name": found.group(2).replace("--", "/"), "kind": "dataset" if found.group(1) == "datasets" else "model",
                    "where": "Hugging Face cache", "bytes": _size(entry / "blobs"), "complete": not partial, "files": files})  # fmt: skip
    library = Path.home() / ".ollama" / "models" / "manifests"
    try:
        tags = [p for p in library.rglob("*") if p.is_file()]
    except OSError:
        tags = []
    for tag in sorted(tags):
        out.append({"name": f"{tag.parent.name}:{tag.name}", "kind": "model", "where": "Ollama", "bytes": 0,
                    "complete": True, "files": []})  # fmt: skip
    return out


def _gb(size: int) -> str:
    if size <= 0:
        return ""
    return f"{size / 1024**3:.1f} GB" if size >= 1024**3 else f"{max(1, size // 1024**2)} MB"


def _model_wish(segment: list[str]) -> tuple[str, str, list[str]] | None:
    """(where, name, the single files asked for) if this part of a command downloads a model or a dataset."""
    words = list(segment)
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words.pop(0)
    names = [_tool(token) for token in words]
    if names[:2] in (["huggingface-cli", "download"], ["hf", "download"]):
        rest = [word for word in words[2:] if not word.startswith("-")]
        if rest:
            return "Hugging Face cache", rest[0], rest[1:]
    if names[:2] == ["ollama", "pull"] and len(words) > 2:
        return "Ollama", words[2] if ":" in words[2] else words[2] + ":latest", []
    return None


def check(command: str, folder: Path) -> dict[str, Any]:
    """Read a command before it is reserved as a run.

    Returns ``refuse`` (a reason, when everything that the command would download is here already) and
    ``note`` (what is here and what is not, when only a part is). Both are empty for any other command,
    and whenever the check cannot be sure.
    """
    have: list[str] = []
    missing: list[str] = []
    newer: list[str] = []
    sure = True
    downloads = False
    environment = any("=" in word and word.split("=")[0] in ("HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE")
                      for word in command.split())  # fmt: skip
    for segment in _segments(command):
        on_purpose = bool(ON_PURPOSE & set(segment))
        arguments = _pip_arguments(segment)
        if arguments is not None:
            downloads = True
            wanted, unclear = _requirements(arguments, folder)
            python = python_for(segment, folder)
            packages = installed(python) if python else None
            if packages is None or unclear or on_purpose or not wanted:
                sure = False
            for package, wish in wanted:
                version = (packages or {}).get(name_of(package))
                if version is None:
                    missing.append(package)
                    continue
                fit = fits(version, wish)
                if fit is None:
                    sure = False
                (have if fit is not False else newer).append(f"{package} {version}")
            continue
        wish_for = _model_wish(segment)
        if wish_for is not None:
            downloads = True
            where, name, files = wish_for
            found = next(
                (m for m in models() if m["where"] == where and m["name"].lower() == name.lower()), None
            )
            if on_purpose or environment or "--repo-type" in segment and found and found["kind"] != "dataset":
                sure = False
            if found is None or not found["complete"] or any(f not in found["files"] for f in files):
                missing.append(name)
            else:
                size = _gb(found["bytes"])
                have.append(f"{name} ({size + ', ' if size else ''}{where})")
            continue
        sure = False  # this part of the command does other work: the run is more than a download
    if not downloads or not (have or newer):
        return {"refuse": "", "note": ""}
    if sure and not missing and not newer:
        return {
            "refuse": "everything that this command would download is on this computer already: "
            + ", ".join(have)
            + ". No download is necessary, so do not reserve this run. Use what is there. If a package must be "
            "newer, reserve `pip install --upgrade NAME`. If one is broken, reserve `pip install --force-reinstall "
            "NAME` and say why in --expect.",
            "note": "",
        }
    parts = [f"Already on this computer: {', '.join(have)}." if have else ""]
    parts.append(
        f"Installed in a version that does not fit: {', '.join(newer)}. An upgrade is necessary."
        if newer
        else ""
    )
    parts.append(f"Not on this computer yet: {', '.join(missing)}." if missing else "")
    return {"refuse": "", "note": " ".join(part for part in parts if part)}


def report(names: list[str], folder: Path) -> str:
    """The answer of ``arf have``: for each name, whether that package or model is here."""
    python = _default_python()
    packages = installed(python) or {}
    found_models = models()
    if not names:
        lines = [
            f"Python packages of {python}: {len(packages)} installed. Ask for one by name: arf have torch"
        ]
        if found_models:
            lines.append("Models and datasets on this computer:")
            lines += [f"  {m['name']} ({m['kind']}, {_gb(m['bytes']) + ', ' if m['bytes'] else ''}{m['where']}"
                      + ("" if m["complete"] else ", not complete") + ")" for m in found_models[:40]]  # fmt: skip
        else:
            lines.append(
                "Models and datasets on this computer: none found in the Hugging Face cache or in Ollama."
            )
        return "\n".join(lines)
    lines = []
    for name in names:
        version = packages.get(name_of(name))
        model = next(
            (m for m in found_models if m["name"].lower() in (name.lower(), name.lower() + ":latest")), None
        )
        if version is not None:
            lines.append(f"{name}: installed, version {version}. Do not download it again.")
        elif model is not None:
            size = _gb(model["bytes"])
            state = (
                "on this computer"
                if model["complete"]
                else "on this computer, but the download is not complete"
            )
            lines.append(
                f"{name}: {state} ({size + ', ' if size else ''}{model['where']}). Do not download it again."
            )
        else:
            lines.append(f"{name}: not on this computer.")
    lines.append(f"This checked {python}, the Hugging Face cache and Ollama.")
    return "\n".join(lines)
