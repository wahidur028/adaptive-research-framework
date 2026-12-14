#!/usr/bin/env python3
"""Check the skills that ship inside the plugin, and keep their catalog.

    python3 tools/check_local_skills.py            check; exit code 1 if something is wrong
    python3 tools/check_local_skills.py --write    write plugin/skill-catalog.json after you reviewed the change

What it checks is structure: front matter, names, the files and headings a skill links to, the procedures
each agent preloads, and that the catalog holds the hash of every file as it is now. A package that passes
can still hold poor scientific advice, and nothing here shows that an agent loaded or followed a skill.

Two kinds of skill ship in the plugin. ARF's own procedures follow the house form (five named parts, a
description that says when to use the skill and when not). A package that came from the owner is kept byte
for byte instead: its hash as received stands in SKILLS, the house form is not laid on it, and any change
to it is a fault here until the owner sends a new package.

The catalog is not signed. It records what the builder released; it is not a proof of trust. Write it only
after you have read the change that it will record.

The aggregate hash of a skill: for each file in order of its relative name, the name, a zero byte, the
SHA-256 of the file in hex, and a line feed; then the SHA-256 of all that as UTF-8.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugin"
CATALOG = PLUGIN / "skill-catalog.json"
# Each bundled skill: where it comes from, and which agents preload it. The research lead uses "research"
# itself and is no sub-agent, so that skill has no agent binding.
SKILLS: dict[str, dict[str, Any]] = {
    "research": {"origin": "ARF, original", "agents": []},
    "research-handoff": {"origin": "ARF, original", "agents": "all"},
    "scientific-evidence": {"origin": "ARF, original", "agents": ["research-team", "evidence-verifier"]},
    "experiment-design": {"origin": "ARF, original", "agents": ["architecture-team", "experiment-team", "design-reviewer"]},
    "research-code-validation": {"origin": "ARF, original", "agents": ["coding-team", "code-validation"]},
    "adversarial-review": {"origin": "ARF, original", "agents": ["red-team", "devils-advocate", "adjudicator", "contribution-panel", "novelty-reviewer", "methods-reviewer", "area-chair", "handling-editor"]},
    # "received" is the aggregate hash of the package as the owner sent it (archive of 2 Dec 2026, 21:49,
    # SHA-256 5ad321ab59d7ea98ccb6eeb2fe1e851ded30fd1637ee09a754c5fea073757f77). It changes only with a new package.
    "academic-writing": {
        "origin": "the owner's package, kept byte for byte as received on 2 Dec 2026", "agents": ["writing-team"],
        "received": "a5bcdd792af8aec3f3bb0eb7629547e16bcb4cc5bcfc7b342669a339e17c8b6e",
    },
}  # fmt: skip
# Packages of the owner that the plan binds and that were not supplied to the builder. They are named so
# that their absence is visible. Nothing preloads them until the files are here.
EXPECTED = {
    "academic-research-presentation": {"agents": [], "note": "the owner's package, loaded for presentation work; not supplied (only academic-writing came on 2 Dec 2026)"},
}  # fmt: skip
TECHNIQUES = [
    "Agent Skills specification and creator guidance (agentskills.io)",
    "Anthropic: Skill authoring best practices; skill-creator",
    "Claude Code: plugin components and skill preloading in sub-agents",
    "The second reviewer's skill build contract of 2 Dec 2026 (docs/skills/received-2026-12-02)",
]
ALLOWED_KEYS = {"name", "description"}
HOUSE_PARTS = (
    "## Purpose and boundaries",
    "## Inputs",
    "## Procedure",
    "## Outputs and checks",
    "## Failure and stopping",
)
# What makes a picture able to act when something opens it: a script, a handler, a link, embedded HTML.
ACTING_PICTURE = re.compile(r"<script|javascript:|<foreignObject|\son[a-z]+\s*=|\bhref\s*=", re.IGNORECASE)
LINK = re.compile(r"\]\(([^)\s]+)\)")
FORBIDDEN_IN_AGENT = ("hooks", "mcpServers", "permissionMode", "allowed-tools", "tools", "initialPrompt")


def front(text: str) -> tuple[dict[str, Any], list[str]]:
    """The front matter of a skill or an agent, read by ARF's narrow convention. Returns the fields and faults.

    The convention is narrower than YAML on purpose: `key: value` on one line without a colon followed by a
    space in the value, or `key: >-` followed by indented lines, or `key:` followed by `  - item` lines.
    """
    faults: list[str] = []
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return {}, ["the file has no front matter between two lines of ---"]
    fields: dict[str, Any] = {}
    key = ""
    for line in text[4:].split("\n---\n", 1)[0].splitlines():
        if not line.strip():
            continue
        if line.startswith("  - ") and key and isinstance(fields.get(key), list):
            fields[key].append(line[4:].strip())
        elif line.startswith("  ") and key and isinstance(fields.get(key), str):
            fields[key] = (fields[key] + " " + line.strip()).strip()
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*:.*", line):
            key, _, value = line.partition(":")
            value = value.strip()
            if value in (">-", ">", "|", "|-"):
                fields[key] = ""
            elif value == "":
                fields[key] = []
            elif ": " in value or value.startswith(("[", "{", "&", "*", "!", "%", "@", "`")) or " #" in value:
                faults.append(
                    f"'{key}' has a value that a strict YAML reader refuses: write it as a folded text (>-)"
                )
                fields[key] = value
            else:
                fields[key] = value.strip("\"'")
        else:
            faults.append(f"a line that the convention does not know: {line.strip()[:50]!r}")
    return fields, faults


def slug(heading: str) -> str:
    """The name a heading gets as a link target: lower case, no punctuation, a hyphen for each space."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def links(name: str, folder: Path) -> list[str]:
    """Every link in the text files of one skill must lead to a file, and to a heading, inside that skill."""
    out: list[str] = []
    top = folder.resolve()
    for file in sorted(folder.rglob("*.md")):
        here = file.relative_to(folder).as_posix()
        for link in LINK.findall(file.read_text(encoding="utf-8")):
            if re.match(r"[a-z][a-z0-9+.-]*:", link):
                continue  # an address on the web, or mail: not a file of the skill
            path, _, anchor = link.partition("#")
            target = (file.parent / path).resolve() if path else file.resolve()
            if not target.is_file() or top not in target.parents:
                out.append(f"{name}: '{here}' links to '{path}', which is not in the skill")
                continue
            if anchor:
                heads = re.findall(r"^#{1,6}\s+(.+?)\s*$", target.read_text(encoding="utf-8"), re.MULTILINE)
                if anchor not in {slug(head) for head in heads}:
                    out.append(f"{name}: '{here}' links to the heading '#{anchor}', which is not there")
    return out


def file_hashes(folder: Path) -> dict[str, str]:
    out = {}
    for file in sorted(folder.rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts:
            out[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return out


def aggregate(hashes: dict[str, str]) -> str:
    text = "".join(f"{name}\0{digest}\n" for name, digest in sorted(hashes.items()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def agents() -> dict[str, dict[str, Any]]:
    out = {}
    for file in sorted((PLUGIN / "agents").glob("*.md")):
        fields, faults = front(file.read_text(encoding="utf-8"))
        out[file.stem] = {"fields": fields, "faults": faults}
    return out


def bindings() -> dict[str, list[str]]:
    """For each skill: the agents that should preload it."""
    names = sorted(agents())
    return {
        skill: (names if meta["agents"] == "all" else sorted(meta["agents"]))
        for skill, meta in SKILLS.items()
    }


def build() -> dict[str, Any]:
    version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    skills = {}
    for name, meta in SKILLS.items():
        hashes = file_hashes(PLUGIN / "skills" / name)
        own = "received" not in meta
        skills[name] = {
            "origin": meta["origin"],
            "licence": "the licence of ARF (not chosen yet)" if own else "no licence text in the package; the owner's own material",
            "version": version if own else "as received; the package states no version",
            "loading": "by the research lead" if name == "research" else "preloaded by the agents below (Claude Code: skills)",
            "agents": bindings()[name], "files": hashes, "sha256": aggregate(hashes),
        }  # fmt: skip
    return {
        "note": "Structure and provenance only. Not signed. It does not show that an agent loaded or followed a skill.",
        "plugin": "arf", "skills": skills, "expected_not_supplied": EXPECTED, "techniques": TECHNIQUES,
    }  # fmt: skip


def problems() -> list[str]:
    out: list[str] = []
    on_disk = sorted(p.name for p in (PLUGIN / "skills").iterdir() if p.is_dir())
    if on_disk != sorted(SKILLS):
        out.append(f"the skills on disk are {on_disk}; the tool knows {sorted(SKILLS)}")
    guides = {p.stem for p in (PLUGIN / "skills" / "research" / "references").glob("*.md")}
    for name, meta in SKILLS.items():
        own = "received" not in meta  # ARF's own procedure; otherwise a package that came from the owner
        folder = PLUGIN / "skills" / name
        file = folder / "SKILL.md"
        if not file.is_file():
            out.append(f"{name}: no SKILL.md")
            continue
        text = file.read_text(encoding="utf-8")
        fields, faults = front(text)
        out += [f"{name}: {fault}" for fault in faults]
        if set(fields) != ALLOWED_KEYS:
            out.append(
                f"{name}: the front matter has {sorted(fields)}; this project uses name and description only"
            )
        if fields.get("name") != name or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
            out.append(
                f"{name}: the name must be the folder name, in lower case with hyphens, at most 64 characters"
            )
        description = str(fields.get("description", ""))
        if not 40 <= len(description) <= 1024 or "<" in description:
            out.append(
                f"{name}: the description has {len(description)} characters; it needs 40 to 1024 and no angle bracket"
            )
        if name != "research" and not re.search(r"\bUse (when|for)\b", description):
            out.append(f"{name}: the description does not say when to use the skill")
        if own and name != "research" and "Do not use" not in description:
            out.append(f"{name}: the description does not say what the skill is not for")
        if len(text.splitlines()) >= 500:
            out.append(f"{name}: SKILL.md has 500 lines or more")
        if own and name != "research":
            for head in HOUSE_PARTS:
                if head not in text:
                    out.append(f"{name}: the part '{head}' is missing")
        if not own and aggregate(file_hashes(folder)) != meta["received"]:
            out.append(
                f"{name}: differs from the package as the owner sent it. It is kept byte for byte: put the "
                "received files back, or record the hash of a new package from the owner in SKILLS"
            )
        out += links(name, folder)
        for guide in re.findall(r"arf guide ([a-z][a-z-]+)", text):
            if guide not in guides:
                out.append(f"{name}: names the guide '{guide}', which does not exist")
        for link in re.findall(r"`((?:assets|references|examples|templates)/[A-Za-z0-9._/-]+)`", text):
            if not link.endswith("/") and not (folder / link).is_file():
                out.append(f"{name}: points to '{link}', which is not in the skill")
        for path in folder.rglob("*"):
            if path.is_symlink() or (path.is_file() and path.suffix in (".py", ".sh", ".js", ".exe")):
                out.append(
                    f"{name}: '{path.relative_to(folder)}' is a link or a program; a bundled skill is text only"
                )
            if path.name in ("hooks.json", ".mcp.json") or (path.name == "agents" and own):
                out.append(f"{name}: '{path.relative_to(folder)}' would give the skill powers of its own")
            if (
                path.name == "agents"
                and not own
                and (not path.is_dir() or sorted(p.name for p in path.iterdir()) != ["openai.yaml"])
            ):
                out.append(
                    f"{name}: 'agents' may hold only openai.yaml, the settings file of another host. "
                    "A Claude Code agent is a Markdown file in the agents folder of the plugin"
                )
            if (
                path.is_file()
                and path.suffix == ".svg"
                and ACTING_PICTURE.search(path.read_text(encoding="utf-8", errors="replace"))
            ):
                out.append(
                    f"{name}: '{path.relative_to(folder)}' is a picture that can act: it holds a script, "
                    "a handler or a link"
                )
        if (folder / "evals").exists():
            out.append(
                f"{name}: test scenarios with their expected answers must not ship inside a skill (evals/skills/)"
            )
    wanted = bindings()
    for agent, seen in agents().items():
        out += [f"agent {agent}: {fault}" for fault in seen["faults"]]
        fields = seen["fields"]
        if fields.get("name") != agent:
            out.append(f"agent {agent}: the name in the file is '{fields.get('name')}'")
        for key in FORBIDDEN_IN_AGENT:
            if key in fields:
                out.append(
                    f"agent {agent}: '{key}' in the front matter; an agent of this plugin gets no powers there"
                )
        should = sorted(f"arf:{skill}" for skill, names in wanted.items() if agent in names)
        has = sorted(fields.get("skills") or [])
        if has != should:
            out.append(f"agent {agent}: preloads {has}; the binding says {should}")
        for skill in has:
            if skill.removeprefix("arf:") in EXPECTED:
                out.append(f"agent {agent}: preloads '{skill}', which is not in the plugin")
    try:
        stored = json.loads(CATALOG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        out.append(
            "plugin/skill-catalog.json is missing or cannot be read: review the skills, then run this tool with --write"
        )
        return out
    if stored != build():
        changed = [
            name
            for name in SKILLS
            if stored.get("skills", {}).get(name, {}).get("sha256") != build()["skills"][name]["sha256"]
        ]
        out.append(
            "plugin/skill-catalog.json does not match the skills"
            + (f" (changed: {', '.join(changed)})" if changed else "")
            + ": review the change, then run this tool with --write"
        )
    return out


def main() -> int:
    if "--write" in sys.argv:
        CATALOG.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
        print(f"wrote {CATALOG.relative_to(ROOT)}")
    found = problems()
    for problem in found:
        print(f"FAILED   {problem}")
    if not found:
        print(
            f"passed   {len(SKILLS)} bundled skills, their files, their links and the bindings of {len(agents())} agents"
        )
        kept = [name for name, meta in SKILLS.items() if "received" in meta]
        print(f"passed   kept byte for byte as the owner sent it: {', '.join(kept)}")
    for name, meta in EXPECTED.items():
        print(f"not here {name}: {meta['note']}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
