"""The Exposure Score: how much unresolved weakness a claim still carries (section 7 of the owner's package).

It is an ordinal review aid. It is not a probability that the claim is true and it never passes a gate.
An unknown rating widens the interval; it never counts as "no weakness".

Results are whole hundredths (2222 means 22.22), because the project record holds no floats.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from . import spec


class ExposureError(ValueError):
    """The record is not a valid exposure record. The message says what to fix."""


def _bounds(rating: Any) -> tuple[int, int] | None:
    """A rating as (low, high), or None for unknown. Accepts 0 to 4, [low, high], None or "U"."""
    if rating is None or rating == "U":
        return None
    pair = rating if isinstance(rating, list) else [rating, rating]
    if len(pair) != 2 or any(type(r) is not int or not 0 <= r <= 4 for r in pair) or pair[0] > pair[1]:
        raise ExposureError('a rating is a whole number from 0 to 4, a range [low, high], or "U" for unknown')
    return pair[0], pair[1]


def _hundredths(value: Fraction) -> int:
    return math.floor(value * 100 + Fraction(1, 2))


def score(record: Any) -> dict[str, int]:
    """Check a record and return its exposure interval and assessment coverage, in hundredths."""
    dimensions = record.get("dimensions") if isinstance(record, dict) else None
    wanted = list(spec.EXPOSURE_DIMENSIONS)
    if not isinstance(dimensions, list) or not all(isinstance(d, dict) for d in dimensions):
        raise ExposureError('an exposure record is a JSON object with a list "dimensions"')
    if [d.get("id") for d in dimensions] != wanted:
        raise ExposureError(
            f"the dimensions must be exactly {', '.join(wanted)}, once each and in this order"
        )
    total = low = high = known = Fraction(0)
    for d in dimensions:
        weight = d.get("weight", 1)
        if type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0:
            raise ExposureError(f"{d['id']}: a weight is a positive number")
        w = Fraction(weight)
        total += w
        bounds = _bounds(d.get("rating"))
        if bounds is None:
            high += 4 * w
            continue
        if not str(d.get("rationale", "")).strip():
            raise ExposureError(
                f'{d["id"]}: a known rating needs a rationale. Use "U" if it was not assessed.'
            )
        known += w
        low += bounds[0] * w
        high += bounds[1] * w
    return {
        "low": _hundredths(25 * low / total),
        "high": _hundredths(25 * high / total),
        "coverage": _hundredths(100 * known / total),
    }


def template() -> dict[str, Any]:
    """An empty record: every dimension unknown, with its question as a reminder."""
    return {
        "claim": "the claim this record rates, with its version",
        "dimensions": [
            {"id": key, "question": question, "rating": "U", "rationale": "", "evidence": [], "findings": []}
            for key, question in spec.EXPOSURE_DIMENSIONS.items()
        ],
    }


def show(result: dict[str, int]) -> dict[str, str]:
    return {key: f"{value // 100}.{value % 100:02d}" for key, value in result.items()}
