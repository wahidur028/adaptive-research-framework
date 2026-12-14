"""Structured evidence checks for studies that require linked research records."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .claims import FIELD, FormatError, audit_entries
from .encoding import encode

POLICY_FIELD = "evidence_policy"
LINKED = "linked-v1"
SOURCE_ARTIFACTS = {"review": "evidence-table", "theory": "proof", "qualitative": "source-record"}
LINKED_ARTIFACTS = frozenset(("claims", "protocol", "analysis-freeze", "confirmation-result", "claim-audit"))


def digest(data: Any) -> str:
    return hashlib.sha256(encode(data)).hexdigest()


def signature(artifact: dict[str, Any]) -> str:
    return str(artifact.get("evidence_sha", artifact["sha256"]))


def fields(text: str, required: tuple[str, ...]) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in text.splitlines():
        match = FIELD.match(line)
        if match:
            key, value = match[1].strip().lower(), match[2].strip()
            if key in required:
                if key in data:
                    raise FormatError(f"'{key}' is specified more than once")
                data[key] = value
    for key in required:
        if not data.get(key):
            raise FormatError(f"give '{key}' as a bold field with a value")
    return data


def identifiers(text: str, pattern: str) -> list[str]:
    values = [item.strip() for item in text.split(",")]
    if len(set(values)) != len(values) or not all(re.fullmatch(pattern, item) for item in values):
        raise FormatError(f"expected unique comma-separated entries matching {pattern}")
    return values


def local_path(root: Path, name: str) -> Path:
    try:
        base = root.resolve(strict=True)
        relative = Path(name)
        if relative.anchor or ".." in relative.parts:
            raise ValueError("expected a relative project path")
        path = (base / relative).resolve(strict=True)
        if base not in path.parents or not path.is_file():
            raise ValueError("expected a file inside the study")
    except (OSError, RuntimeError, ValueError) as exc:
        raise FormatError(f"'{name}' is not a readable study-relative file") from exc
    if ".arf" in {item.casefold() for item in path.relative_to(base).parts}:
        raise FormatError("the study record cannot be used as a run input or split manifest")
    return path


def split_units(document: Any) -> list[str]:
    """Check the declared sampling or group units and return hashed held-out IDs."""
    names = ("train", "validation", "test")
    if not isinstance(document, dict) or set(document) - {*names, "order"}:
        raise FormatError("the split manifest needs train, validation and test lists, with optional order")
    groups: list[set[str]] = []
    used: set[str] = set()
    for name in names:
        values = document.get(name)
        if not isinstance(values, list) or not all(
            isinstance(unit, str) and unit and unit == unit.strip() for unit in values
        ):
            raise FormatError(f"'{name}' must list stable, nonblank sampling or group IDs")
        split = set(values)
        if len(split) != len(values) or used & split:
            raise FormatError(f"duplicate or overlapping units in '{name}'")
        groups.append(split)
        used.update(split)
    if not groups[-1]:
        raise FormatError("test must name at least one held-out unit")
    if "order" in document:
        order = document["order"]
        if (
            not isinstance(order, dict)
            or set(order) != used
            or not all(type(i) is int for i in order.values())
        ):
            raise FormatError("order must give an integer chronological position for every unit")
        populated = [group for group in groups if group]
        for before, after in zip(populated, populated[1:], strict=False):
            if max(order[unit] for unit in before) >= min(order[unit] for unit in after):
                raise FormatError(
                    "chronological units must run from train to validation to test without overlap"
                )
    return sorted(digest(unit) for unit in groups[-1])


def freeze(root: Path, text: str, experiments: dict[str, Any]) -> dict[str, Any]:
    data = fields(text, ("split manifest", "frozen inputs", "confirmation experiments", "decision rule"))
    selected = identifiers(data["confirmation experiments"], r"E\d+")
    if any(experiment not in experiments for experiment in selected):
        raise FormatError("confirmation experiments must be present in the registered protocol")
    split = local_path(root, data["split manifest"])
    try:
        raw = split.read_bytes()
        units = split_units(json.loads(raw.decode("utf-8")))
        inputs = json.loads(data["frozen inputs"])
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FormatError("read the split manifest and frozen input list as UTF-8 JSON") from exc
    if (
        not isinstance(inputs, list)
        or not inputs
        or not all(isinstance(path, str) and path for path in inputs)
    ):
        raise FormatError("frozen inputs must be a nonempty JSON array of study-relative file paths")
    tracked = {name: file_digest(local_path(root, name)) for name in inputs}
    tracked[data["split manifest"]] = hashlib.sha256(raw).hexdigest()
    return {"experiments": selected, "test_units": units, "inputs": tracked}


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def changed_inputs(root: Path, inputs: dict[str, str]) -> list[str]:
    changed = []
    for name, expected in inputs.items():
        try:
            matches = file_digest(local_path(root, name)) == expected
        except (FormatError, OSError):
            matches = False
        if not matches:
            changed.append(name)
    return changed


def run_signature(job: dict[str, Any]) -> str:
    return digest(
        {
            "experiment": job["experiment"],
            "exit_code": job["exit_code"],
            "results": job["results"],
        }
    )


def successful_run(jobs: dict[str, dict[str, Any]], name: str) -> dict[str, Any]:
    job = jobs.get(name)
    if not job or job["state"] != "settled" or job.get("exit_code") != 0 or not job["results"]:
        raise FormatError(f"'{name}' needs a completed successful run and a recorded result")
    return job


def confirmation(text: str, jobs: dict[str, dict[str, Any]], frozen: dict[str, Any]) -> dict[str, Any]:
    runs = identifiers(fields(text, ("run ids",))["run ids"], r"J\d+")
    experiments = set()
    hashes = {}
    for name in runs:
        job = successful_run(jobs, name)
        if job.get("confirmation") != signature(frozen):
            raise FormatError(f"'{name}' was not launched under the current freeze")
        experiments.add(job["experiment"])
        hashes[name] = run_signature(job)
    if experiments != set(frozen["freeze"]["experiments"]):
        raise FormatError(
            "link a successful run with recorded results for every declared confirmation experiment"
        )
    return {"refs": {"analysis-freeze": signature(frozen)}, "runs": hashes}


def audit_links(
    text: str,
    artifacts: dict[str, dict[str, Any]],
    jobs: dict[str, dict[str, Any]],
    study_type: str,
) -> dict[str, Any]:
    runs: dict[str, str] = {}
    refs: dict[str, str] = {}
    per_claim: dict[str, Any] = {}
    primary = SOURCE_ARTIFACTS.get(
        study_type, "confirmation-result" if study_type == "experiment" else "results"
    )
    for claim, block in audit_entries(text).items():
        if block["status"].lower() not in ("supported", "refuted"):
            continue
        required = identifiers(block.get("evidence artifacts", ""), r"[a-z][a-z0-9-]*")
        if primary not in required:
            raise FormatError(f"{claim} must link the registered '{primary}' artifact")
        for name in required:
            if name == "claim-audit" or name not in artifacts:
                raise FormatError(f"{claim} links an unregistered or self-referencing artifact '{name}'")
            refs[name] = signature(artifacts[name])
        names = []
        if study_type in ("experiment", "exploratory"):
            names = identifiers(block.get("run ids", ""), r"J\d+")
            protocol = artifacts.get("protocol", {}).get("experiments", {})
            confirmed = artifacts[primary].get("links", {}).get("runs", {})
            for name in names:
                job = successful_run(jobs, name)
                if claim not in protocol.get(job["experiment"], []):
                    raise FormatError(f"'{name}' does not test {claim} in the registered protocol")
                fingerprint = run_signature(job)
                if study_type == "experiment" and confirmed.get(name) != fingerprint:
                    raise FormatError(
                        f"'{name}' is not part of the recorded confirmation result or has changed"
                    )
                runs[name] = fingerprint
        per_claim[claim] = {"artifacts": required, "runs": names}
    return {"refs": refs, "runs": runs, "claims": per_claim}
