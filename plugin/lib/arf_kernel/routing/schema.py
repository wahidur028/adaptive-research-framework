"""Shared role-bound function definitions and ARF tool-argument checks."""

from __future__ import annotations

from typing import Any

from .models import LEAD, Hold, WorkRequest

Json = dict[str, Any]


def matches(value: Any, spec: Json) -> bool:
    """Check the flat function schemas used by ARF. The broker still checks permissions."""
    kind = spec.get("type")
    if "enum" in spec and value not in spec["enum"]:
        return False
    if kind == "array":
        return isinstance(value, list) and all(matches(item, spec["items"]) for item in value)
    if kind == "object":
        props = spec.get("properties", {})
        return (
            isinstance(value, dict)
            and set(spec.get("required", ())) <= value.keys() <= props.keys()
            and all(matches(item, props[key]) for key, item in value.items())
        )
    return (
        (kind == "string" and isinstance(value, str))
        or (kind == "integer" and type(value) is int)
        or (kind == "boolean" and type(value) is bool)
        or (kind == "number" and type(value) in (int, float))
    )


def tools(request: WorkRequest) -> dict[str, Json]:
    result = {}
    for tool in request.tools:
        name = tool["name"]
        if name in result or (name == "arf_assign_team" and request.role != LEAD):
            raise Hold("The supplied tool set does not match this role.")
        result[name] = {
            "name": name,
            "description": tool["description"],
            "parameters": tool["inputSchema"],
        }
    return result
