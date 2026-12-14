"""Checked formats for claims, experiments and the claim audit.

The format follows the Agent-Native Research Artifact (ARA) schema of the AI Research Skills Library
by Orchestra Research (MIT licence; see THIRD_PARTY_NOTICES.md): a claim is a block ``## C01: title``
with named fields, an experiment is a block ``## E01: title`` that says which claims it tests.
The kernel checks the form and the links. It cannot check that a statement is true.
"""

from __future__ import annotations

import re

from . import spec

HEAD = re.compile(r"^##\s+([CE]\d+)\s*:\s*(.*)$")
FIELD = re.compile(r"^\s*[-*]\s*\*\*(.+?)\*\*\s*:\s*(.*)$")
EMPTY = ("", "[]", "none", "none yet", "n/a", "tbd", "todo", "-")


class FormatError(ValueError):
    """The file is not in the format. The message names what to fix."""


def _blocks(text: str, letter: str) -> dict[str, dict[str, str]]:
    """Read ``## C01: title`` blocks into {id: {field name in lower case: value}}."""
    out: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    field = ""
    for line in text.splitlines():
        head = HEAD.match(line)
        if head or line.startswith("# "):
            current, field = None, ""
            if head and head.group(1).startswith(letter):
                if head.group(1) in out:
                    raise FormatError(f"{head.group(1)} is there twice. Each id is used once.")
                current = out.setdefault(head.group(1), {"title": head.group(2).strip()})
            continue
        if current is None:
            continue
        named = FIELD.match(line)
        if named:
            field = named.group(1).strip().lower()
            current[field] = named.group(2).strip()
        elif field and line.strip():
            current[field] = (current[field] + " " + line.strip()).strip()
    return out


def _has(block: dict[str, str], name: str) -> bool:
    return block.get(name.lower(), "").strip().lower() not in EMPTY


def _need(key: str, block: dict[str, str], names: tuple[str, ...]) -> None:
    for name in names:
        if not _has(block, name):
            raise FormatError(f"{key} has no '{name}'. Write it as a line:  - **{name}**: ...")


def _ids(value: str, letter: str) -> list[str]:
    return re.findall(rf"\b{letter}\d+\b", value)


def check_claims(text: str) -> dict[str, str]:
    """Check a claims file and return {claim id: status}."""
    found = _blocks(text, "C")
    if not found:
        raise FormatError("there is no claim. A claim starts with a line like:  ## C01: short title")
    for key, block in found.items():
        _need(key, block, ("Statement", "Status", "Falsification criteria"))
        if block["status"].lower() not in spec.CLAIM_STATUSES:
            raise FormatError(f"{key}: the Status must be one of: {', '.join(spec.CLAIM_STATUSES)}")
        for other in _ids(block.get("dependencies", ""), "C"):
            if other not in found:
                raise FormatError(f"{key} depends on {other}, and there is no claim {other}")
    return {key: block["status"].lower() for key, block in found.items()}


def check_protocol(text: str, claims: dict[str, str], *, linked: bool = False) -> dict[str, list[str]]:
    """Check the experiments of a protocol against the claims and return {experiment id: claim ids}."""
    found = _blocks(text, "E")
    if not found:
        raise FormatError(
            "there is no experiment. An experiment starts with a line like:  ## E01: short title"
        )
    out: dict[str, list[str]] = {}
    for key, block in found.items():
        _need(key, block, ("Verifies", "Setup", "Procedure", "Metrics", "Expected outcome", "Baselines"))
        if linked:
            _need(key, block, ("Split policy", "Tuning budget", "Seeds or units", "Decision rule"))
        out[key] = _ids(block["verifies"], "C")
        if not out[key]:
            raise FormatError(f"{key}: 'Verifies' names no claim. Write the claim ids, for example C01")
        for claim in out[key]:
            if claim not in claims:
                raise FormatError(f"{key} verifies {claim}, and there is no claim {claim}")
    tested = {claim for ids in out.values() for claim in ids}
    for claim, state in claims.items():
        if state == "hypothesis" and claim not in tested:
            raise FormatError(f"{claim} has no experiment that tests it. Add one, or change the claim.")
    return out


def audit_entries(text: str) -> dict[str, dict[str, str]]:
    return _blocks(text, "C")


def check_audit(text: str, claims: dict[str, str]) -> dict[str, str]:
    """Check the final audit of the claims and return {claim id: final status}."""
    found = audit_entries(text)
    for key in claims:
        if key not in found:
            raise FormatError(f"the audit does not cover {key}. Every claim needs a block:  ## {key}: title")
    for key, block in found.items():
        if key not in claims:
            raise FormatError(f"the audit names {key}, and there is no claim {key}")
        _need(key, block, ("Status",))
        state = block["status"].lower()
        if state not in spec.AUDIT_STATUSES:
            raise FormatError(
                f"{key}: at the audit the Status must be one of: {', '.join(spec.AUDIT_STATUSES)}"
            )
        if state in ("supported", "refuted"):
            _need(key, block, ("Evidence basis", "Proof"))
    return {key: found[key]["status"].lower() for key in claims}


TEMPLATES = {
    "claims": """# Claims

## C01: short title of the first claim
- **Statement**: One exact sentence that can turn out to be false.
- **Status**: hypothesis
- **Falsification criteria**: The result that would show the statement is wrong: what is measured, and from which value on it fails.
- **Proof**: []
- **Evidence basis**: none yet
- **Interpretation**: A wider reading, kept apart from the statement.
- **Dependencies**: none
""",
    "protocol": """# Protocol

## E01: short title of the first experiment
- **Verifies**: C01
- **Setup**: model, data, hardware
- **Procedure**: the steps, in order
- **Metrics**: what is measured, with units
- **Expected outcome**: the direction only, for example "A is better than B on metric X". No exact numbers.
- **Baselines**: the methods to compare with

## E02: short title of the second experiment
- **Verifies**: C01
- **Setup**: as E01, under a second condition
- **Procedure**: the steps, in order
- **Metrics**: what is measured, with units
- **Expected outcome**: the direction only
- **Baselines**: the methods to compare with
""",
    "claim-audit": """# Claim audit

## C01: short title of the first claim
- **Status**: inconclusive
- **Evidence basis**: What the results directly show, with the table, figure or source.
- **Proof**: E01
""",
}


def template(kind: str) -> str:
    return TEMPLATES[kind]
