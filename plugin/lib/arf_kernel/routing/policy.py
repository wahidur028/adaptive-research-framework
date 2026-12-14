"""Pure routing. All grants, provider bindings and provenance come from trusted code."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .models import LEAD, PRODUCERS, VERIFIER, Hold, Target


def digest(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def normalized(value: str) -> str:
    return value.casefold().strip().removesuffix(":latest")


@dataclass(frozen=True, slots=True)
class Grant:
    """Host-validated grant. binding identifies the approved account or endpoint, never a secret."""

    target: Target
    binding: str
    identity: str
    tools: bool
    mode: str = "tools"
    kind: str = "chat"
    local_attested: bool = False

    @property
    def expected_model(self) -> str:
        """A Claude alias is resolved once at enrollment. All real calls use its pinned ID."""
        if self.target.host == "claude" and self.target.model in {"sonnet", "opus", "haiku"}:
            return self.identity
        return self.target.model

    def usable(self) -> bool:
        return (
            self.tools is True
            and self.mode == "tools"
            and self.kind == "chat"
            and bool(self.binding.strip())
            and bool(normalized(self.identity))
            and normalized(self.target.model) not in {"", "auto", "default", "inherit", "latest"}
            and not re.search(r"(?:^|[\W_])embed(?:ding|dings)?(?:$|[\W_])", self.target.model, re.I)
        )

    @property
    def fingerprints(self) -> frozenset[str]:
        # A name collision on different endpoints is not evidence of independence.
        return frozenset((digest(normalized(self.identity)), digest(normalized(self.target.model))))

    @property
    def stamp(self) -> str:
        return digest(
            [
                self.target.as_dict(),
                self.binding,
                sorted(self.fingerprints),
                self.mode,
                self.kind,
                self.tools,
                self.local_attested,
            ]
        )


class Catalog:
    def __init__(self, grants: Iterable[Grant], *, local_only: bool = False) -> None:
        self._grants: dict[Target, Grant] = {}
        self.local_only = local_only
        for grant in grants:
            if grant.target in self._grants:
                raise Hold("Two provider bindings claim the same selection. Resolve the ambiguity first.")
            self._grants[grant.target] = grant

    def allowed(self, grant: Grant) -> bool:
        if not grant.usable():
            return False
        if not self.local_only:
            return True
        return (
            grant.target.host in {"ollama", "vllm"}
            and grant.local_attested is True
            and not re.search(r"(?:^|[-:/])cloud(?:$|[-:/])", grant.target.model, re.I)
        )

    def require(self, target: Target) -> Grant:
        grant = self._grants.get(target)
        if not grant or not self.allowed(grant):
            raise Hold("A selected model is unavailable or lacks approved research tools. Review the route.")
        return grant

    def inventory(self) -> list[dict[str, str]]:
        return [{**g.target.as_dict(), "mode": g.mode} for g in self._grants.values() if self.allowed(g)]


@dataclass(frozen=True, slots=True)
class Roles:
    reviewers: frozenset[str]

    def __post_init__(self) -> None:
        if self.reviewers & (PRODUCERS | {LEAD}) or not {VERIFIER, "adjudicator"} <= self.reviewers:
            raise Hold("ARF review and production roles are missing or overlap.")

    @classmethod
    def from_arf(cls, permissions: Any) -> Roles:
        if permissions.LEAD != LEAD or frozenset(permissions.PRODUCERS) != PRODUCERS:
            raise Hold("ARF role definitions changed. Check the role map before using Hybrid.")
        result = cls(frozenset(permissions.REVIEWERS))
        if frozenset(permissions.TEAMS) != PRODUCERS | result.reviewers:
            raise Hold("A team is missing from the role map.")
        return result

    def category(self, role: str) -> str:
        if role == LEAD:
            return "primary"
        if role in self.reviewers:
            return "verification"
        if role in PRODUCERS:
            return "specialist"
        raise Hold("Unknown role. No request was sent.")


@dataclass(frozen=True, slots=True)
class Hybrid:
    primary: Grant
    specialist: Grant
    verification: Grant
    overrides: tuple[tuple[str, Grant], ...] = ()
    second_verifier: Grant | None = None
    fallback: tuple[tuple[str, Grant], ...] = ()
    automatic: bool = False
    panel: bool = False
    adjudicator: Grant | None = None
    limits: tuple[tuple[str, int], ...] = ()

    @classmethod
    def resolve(cls, data: Mapping[str, Any], primary: Target | None, catalog: Catalog) -> Hybrid | None:
        if type(data) is not dict:
            raise Hold("Invalid model assignment.")
        if data == {"mode": "single"}:
            # The existing single-model path owns selection, host defaults and chat-only behaviour.
            return None
        allowed = {"mode", "specialist", "verification", "overrides", "second_verifier", "automation"}
        if data.get("mode") != "hybrid" or set(data) - allowed or primary is None:
            raise Hold("Choose Single model or configure Hybrid with a named primary.")

        def resolve_pair(value: Any) -> Grant:
            return catalog.require(Target.parse(value))

        raw = data.get("overrides", {})
        if not isinstance(raw, dict) or set(raw) - PRODUCERS:
            raise Hold("Only registered specialist teams may have overrides.")
        first = catalog.require(primary)
        default = resolve_pair(data.get("specialist"))
        reviewer = resolve_pair(data.get("verification"))
        pairs = tuple((key, resolve_pair(raw[key])) for key in sorted(raw))
        reserve = resolve_pair(data["second_verifier"]) if "second_verifier" in data else None
        from .limits import normalize

        options = data.get("automation", {})
        if type(options) is not dict or set(options) - {
            "fallback",
            "automatic",
            "panel",
            "adjudicator",
            "limits",
        }:
            raise Hold("Invalid Hybrid controls.")
        automatic = options.get("automatic", False)
        panel = options.get("panel", False)
        if type(automatic) is not bool or type(panel) is not bool:
            raise Hold("Explicitly enable automatic selection and independent review.")
        limits = normalize(options.get("limits", {}))
        if set(limits) - {"study_attempts", "role_attempts", "tool_calls", "wall_seconds"} or any(
            n > 1_000_000 for n in limits.values()
        ):
            raise Hold("Use the available study limits up to 1,000,000.")
        judge = resolve_pair(options["adjudicator"]) if "adjudicator" in options else None
        if (panel and not reserve) or (judge and not panel):
            raise Hold("Panel review requires two independent reviewers. Enable it before choosing a judge.")
        backups = options.get("fallback", {})
        defaults = {"primary": first, "specialist": default, "verification": reviewer}
        if type(backups) is not dict or set(backups) - set(defaults):
            raise Hold("Select a fallback only for an existing category.")
        spare = {key: resolve_pair(backups[key]) for key in sorted(backups)}
        if any(g.target == defaults[key].target for key, g in spare.items()):
            raise Hold("A fallback must differ from the designated model.")
        production = [
            first,
            default,
            *(v for _, v in pairs),
            *(v for k, v in spare.items() if k != "verification"),
        ]
        if any(reviewer.fingerprints & g.fingerprints for g in production):
            raise Hold("Independent verification requires a distinct model from every producing model.")
        if reserve and reserve.fingerprints & reviewer.fingerprints:
            raise Hold("The second verifier must be distinct from the first.")
        independent = [reviewer]
        if "verification" in spare:
            independent.append(spare["verification"])
        if panel and reserve:
            independent.append(reserve)
        if judge:
            independent.append(judge)
        for i, candidate in enumerate(independent):
            if any(candidate.fingerprints & g.fingerprints for g in production + independent[:i]):
                raise Hold(
                    "Review and adjudication models must be independent of each other and all producing models."
                )
        return cls(
            first,
            default,
            reviewer,
            pairs,
            reserve,
            tuple(spare.items()),
            automatic,
            panel,
            judge,
            tuple(sorted(limits.items())),
        )

    def value(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            "mode": "hybrid",
            "specialist": self.specialist.target.as_dict(),
            "verification": self.verification.target.as_dict(),
        }
        if self.overrides:
            value["overrides"] = {role: g.target.as_dict() for role, g in self.overrides}
        if self.second_verifier:
            value["second_verifier"] = self.second_verifier.target.as_dict()
        options: dict[str, Any] = {}
        if self.fallback:
            options["fallback"] = {k: g.target.as_dict() for k, g in self.fallback}
        if self.automatic:
            options["automatic"] = True
        if self.panel:
            options["panel"] = True
        if self.adjudicator:
            options["adjudicator"] = self.adjudicator.target.as_dict()
        if self.limits:
            options["limits"] = dict(self.limits)
        if options:
            value["automation"] = options
        return value

    @property
    def stamp(self) -> str:
        return digest(
            [
                self.primary.stamp,
                self.specialist.stamp,
                self.verification.stamp,
                [(k, v.stamp) for k, v in self.overrides],
                self.second_verifier.stamp if self.second_verifier else None,
                *(
                    [
                        self.value()["automation"],
                        [(k, v.stamp) for k, v in self.fallback],
                        self.adjudicator.stamp if self.adjudicator else None,
                    ]
                    if "automation" in self.value()
                    else []
                ),
            ]
        )

    def select(self, roles: Roles, role: str, authors: frozenset[str] = frozenset()) -> Grant:
        category = roles.category(role)
        if category == "primary":
            return self.primary
        if category == "specialist":
            return dict(self.overrides).get(role, self.specialist)
        if not authors & self.verification.fingerprints:
            return self.verification
        if self.second_verifier and not authors & self.second_verifier.fingerprints:
            return self.second_verifier
        raise Hold(
            "The reviewer would check its own model's work. Choose a distinct second verifier or split the order."
        )
