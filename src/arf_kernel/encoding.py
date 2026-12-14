"""Canonical encoding of hashed records.

One value has exactly one byte string, so a hash over the bytes is a hash over
the value (assumption A2 of the verification report). The allowed subset is
small on purpose:

* objects with ASCII string keys, arrays, strings, booleans and null
* integers in the I-JSON safe range
* no floats: ``0.1 + 0.2`` does not print as ``0.3``, so a float has no single spelling

Keys are sorted by code point. With ASCII keys that order is the same in every
language, which is why non-ASCII keys are refused.
"""

from __future__ import annotations

import json
from typing import Any

MAX_INT = 2**53 - 1


class EncodingError(ValueError):
    """The value or the bytes are outside the canonical subset."""


def _check(value: Any, path: str = "$") -> None:
    if value is None or isinstance(value, (bool, str)):
        return
    if isinstance(value, int):
        if not -MAX_INT <= value <= MAX_INT:
            raise EncodingError(f"{path}: integer outside the safe range")
        return
    if isinstance(value, float):
        raise EncodingError(f"{path}: floats are not allowed in a hashed record")
    if isinstance(value, list):
        for i, item in enumerate(value):
            _check(item, f"{path}[{i}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.isascii():
                raise EncodingError(f"{path}: object keys must be ASCII strings")
            _check(item, f"{path}.{key}")
        return
    raise EncodingError(f"{path}: type not allowed: {type(value).__name__}")


def encode(value: Any) -> bytes:
    """Return the canonical bytes of ``value``, or raise EncodingError."""
    _check(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _no_float(text: str) -> Any:
    raise EncodingError(f"floats are not allowed in a hashed record: {text}")


def _no_constant(text: str) -> Any:
    raise EncodingError(f"constant not allowed: {text}")


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, item in pairs:
        if key in out:
            raise EncodingError(f"duplicate key: {key}")
        out[key] = item
    return out


def decode(data: bytes) -> Any:
    """Parse bytes and require that they are the canonical spelling of their value."""
    try:
        value = json.loads(
            data.decode("utf-8"),
            parse_float=_no_float,
            parse_constant=_no_constant,
            object_pairs_hook=_no_duplicates,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EncodingError(f"not valid JSON: {exc}") from exc
    if encode(value) != data:
        raise EncodingError("bytes are not in canonical form")
    return value
