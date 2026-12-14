#!/usr/bin/env python3
"""The checks that every release must pass. See docs/governance/LESSONS.md for why each one exists.

Usage: python3 tools/release_check.py            every check
       python3 tools/release_check.py --static   only the checks that read files (fast)
Exit code 0 means that nothing failed. A skipped check is reported as skipped, never as passed.
"""

from __future__ import annotations

import filecmp
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"Enforced", "Instructed", "Partial", "Missing", "Replaced"}


def static_problems() -> list[str]:
    out: list[str] = []
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    plugin = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    init = (ROOT / "src" / "arf_kernel" / "__init__.py").read_text(encoding="utf-8")
    if plugin["version"] != version or f'"{version}"' not in init:
        out.append(f"the version is not {version} everywhere (pyproject, plugin.json, __init__.py)")
    if f"## {version} " not in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"):
        out.append(f"CHANGELOG.md has no entry for {version}")
    if f"version {version}" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        out.append(f"README.md does not name version {version}")
    src, lib = ROOT / "src" / "arf_kernel", ROOT / "plugin" / "lib" / "arf_kernel"

    def contents(folder: Path) -> dict[Path, bytes]:
        return {
            p.relative_to(folder): p.read_bytes()
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo")
        }

    if contents(src) != contents(lib):
        out.append("Plugin kernel or nested package differs from source. Run tools/build_plugin.py.")
    names = sorted(p.name for p in src.glob("*.py"))
    if names != sorted(p.name for p in lib.glob("*.py")) or filecmp.cmpfiles(src, lib, names, shallow=False)[
        1:
    ] != ([], []):
        out.append("plugin/lib is not a copy of src/arf_kernel: run python3 tools/build_plugin.py")
    pages = sorted(p.name for p in (src / "static").iterdir())
    if filecmp.cmpfiles(src / "static", lib / "static", pages, shallow=False)[1:] != ([], []):
        out.append(
            "plugin/lib/arf_kernel/static is not a copy of the page files: run python3 tools/build_plugin.py"
        )
    pack = json.loads((src / "pack.json").read_text(encoding="utf-8"))
    if len(pack["commit"]) != 40 or len(pack["skills"]) < 90 or not pack["adapted"]:
        out.append(
            "pack.json is not a complete lock of the skill library: run tools/pack_lock.py on a reviewed checkout"
        )
    if pack["commit"][:8] not in (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"):
        out.append("THIRD_PARTY_NOTICES.md does not name the pinned commit of the skill library")
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    pins = dict(re.findall(r"^- src/filelock/(_\w+\.py)  ([0-9a-f]{40})$", notices, re.M))
    if set(pins) != {"_api.py", "_error.py", "_unix.py", "_windows.py", "_util.py"}:
        out.append("Expected the five upstream FileLock pins.")
    for name, blob in pins.items():
        file = src / "_filelock" / name
        raw = file.read_bytes() if file.is_file() else b""
        if hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest() != blob:
            out.append(f"The pinned upstream FileLock file {name} changed.")
    listed = json.loads((src / "libraries.json").read_text(encoding="utf-8"))["libraries"]
    for library in listed:
        if len(library["commit"]) != 40 or not library["skills"] or library["commit"] not in notices:
            out.append(
                f"libraries.json or the notices are incomplete for '{library['name']}': run tools/shelf_lock.py"
            )
        if (library["licence"] != "MIT") != bool(library["restricted"]):
            out.append(
                f"'{library['name']}': a licence other than MIT needs its limit in plain words, and MIT needs none"
            )
    skill = ROOT / "plugin" / "skills" / "research"
    counts = {
        name: len(list((skill / name).glob("*"))) for name in ("references", "assets/templates", "examples")
    }
    if counts["references"] < 12 or counts["assets/templates"] < 23 or not counts["examples"]:
        out.append(f"the research skill folder is not complete: {counts}")
    if len(list((ROOT / "evals" / "skills" / "research").glob("*.json"))) < 3 or (skill / "evals").exists():
        out.append(
            "the test scenarios belong in evals/skills/research (at least three), and never inside the skill"
        )
    checker = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_local_skills.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    out += [
        line.removeprefix("FAILED   ") for line in checker.stdout.splitlines() if line.startswith("FAILED")
    ]
    if len((skill / "SKILL.md").read_text(encoding="utf-8").splitlines()) >= 500:
        out.append("plugin/skills/research/SKILL.md has 500 lines or more: move detail into references/")
    rows = re.findall(
        r"^\| R\d+ \|.*\| (\w+) \|.*\|$",
        (ROOT / "docs" / "governance" / "REQUIREMENTS_MAP.md").read_text(encoding="utf-8"),
        re.M,
    )
    if len(rows) < 40 or set(rows) - STATUSES:
        out.append(
            f"REQUIREMENTS_MAP.md: {len(rows)} rows, statuses outside the list: {sorted(set(rows) - STATUSES)}"
        )
    return out


def main() -> int:
    failed = 0
    for problem in static_problems():
        failed += 1
        print(f"FAILED   {problem}")
    if not failed:
        print(
            "passed   versions, change log, plugin copy, libraries, skill folder and requirements map agree"
        )
    if "--static" in sys.argv:
        return 1 if failed else 0
    commands = [
        ["ruff", "check", "."],
        ["ruff", "format", "--check", "."],
        ["mypy", "src", "tests"],
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
    ]
    if shutil.which("claude"):
        commands += [["claude", "plugin", "validate", "plugin"], ["claude", "plugin", "validate", "."]]
    else:
        print("skipped  claude plugin validate: Claude Code is not on this machine")
    for command in commands:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        lines = (done.stdout + done.stderr).strip().splitlines()
        failed += done.returncode != 0
        print(
            f"{'passed  ' if done.returncode == 0 else 'FAILED  '} {' '.join(command[-3:])}: {lines[-1] if lines else ''}"
        )
    print(
        "\nNOT covered by this tool: a live run on Claude Code or Codex, and what the skill makes an agent do."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
