"""Version-independent data exchanged with ARF's role broker and model transports."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

HOSTS = frozenset({"claude", "codex", "ollama", "vllm"})
LEAD = "research-lead"
PRODUCERS = frozenset(
    {"research-team", "architecture-team", "coding-team", "experiment-team", "writing-team"}
)
VERIFIER = "evidence-verifier"


class Hold(RuntimeError):
    """An explicit researcher decision or correction is required. Never auto-fallback."""


@dataclass(frozen=True, slots=True)
class Target:
    host: str
    model: str

    def __post_init__(self) -> None:
        if type(self.host) is not str or self.host not in HOSTS:
            raise Hold("Choose an available ARF provider.")
        name = self.model
        if (
            type(name) is not str
            or not 1 <= len(name) <= 240
            or name != name.strip()
            or not name.isprintable()
            or name.startswith("-")
            or any(c.isspace() for c in name)
        ):
            raise Hold("An explicit model identifier is required for Hybrid.")

    @classmethod
    def parse(cls, data: Any) -> Target:
        if type(data) is not dict or set(data) != {"host", "model"}:
            raise Hold("Choose a provider and model from the approved inventory.")
        return cls(data["host"], data["model"])

    def as_dict(self) -> dict[str, str]:
        return {"host": self.host, "model": self.model}


@dataclass(frozen=True, slots=True)
class Outcome:
    text: str
    reported_model: str
    reported_host: str


@dataclass(frozen=True, slots=True)
class WorkRequest:
    target: Target
    role: str
    instructions: str
    prompt: str
    tools: tuple[dict[str, Any], ...]
    call: Callable[[str, dict[str, Any]], tuple[bool, str]]
    check: Callable[[], None]


Worker = Callable[[WorkRequest], Outcome]


class Unavailable(Hold):
    """A transport reported an explicit availability or capacity failure."""
