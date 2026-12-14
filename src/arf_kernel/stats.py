"""A small, exact calculator for the numbers of repeated runs. Standard library only.

An agent that works out a mean, an interval or a test in its head gets it wrong often enough to matter.
This program does the arithmetic the same way every time: the same input gives the same output, on any
computer. It reads numbers and writes numbers. It does not read the project record and it changes nothing.

Input, a JSON file:
    {"metric": "accuracy", "higher_is_better": true, "paired": true, "baseline": "bm25",
     "runs": {"bm25": [0.61, 0.63, 0.60, 0.62, 0.61], "dense": [0.66, 0.65, 0.67, 0.64, 0.66]}}
"paired" means that run i of every method used the same seed, split or test item.
"""

from __future__ import annotations

import itertools
import math
import random
import statistics
from typing import Any

from .kernel import KernelError

RESAMPLES = 10000  # bootstrap resamples for an interval
EXACT_LIMIT = 20000  # up to this many rearrangements, the permutation test tries every one
SEED = 20261202  # fixed, so that the same input always gives the same output
LEVEL = 0.95
ALGORITHMS = ("legacy-v1", "stable-v2")


def _numbers(name: str, values: Any) -> list[float]:
    if not isinstance(values, list) or not values:
        raise KernelError(f"'{name}' must be a list of numbers, one for each run")
    out = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
            raise KernelError(f"'{name}' holds '{value}', which is not a finite number")
        out.append(float(value))
    return out


def _interval(samples: list[float]) -> tuple[float, float]:
    ordered = sorted(samples)
    low = ordered[int(math.floor((1 - LEVEL) / 2 * (len(ordered) - 1)))]
    high = ordered[int(math.ceil((1 + LEVEL) / 2 * (len(ordered) - 1)))]
    return low, high


def summary(values: list[float], rng: random.Random) -> dict[str, Any]:
    n = len(values)
    out: dict[str, Any] = {"n": n, "mean": statistics.fmean(values), "sd": None, "low": None, "high": None}
    if n >= 2:
        out["sd"] = statistics.stdev(values)
    if n >= 3:
        means = [statistics.fmean(rng.choices(values, k=n)) for _ in range(RESAMPLES)]
        out["low"], out["high"] = _interval(means)
    return out


def _paired_p(differences: list[float], rng: random.Random) -> tuple[float, bool]:
    """Two-sided sign-flip test of "the mean difference is zero". Returns the p-value and whether it is exact."""
    n = len(differences)
    seen = abs(sum(differences))
    edge = 1e-12 * max(1.0, seen)
    if 2**n <= EXACT_LIMIT:
        hits = sum(
            abs(sum(d * s for d, s in zip(differences, signs, strict=True))) >= seen - edge
            for signs in itertools.product((1, -1), repeat=n)
        )
        return hits / 2**n, True
    hits = sum(
        abs(sum(d * rng.choice((1, -1)) for d in differences)) >= seen - edge for _ in range(EXACT_LIMIT)
    )
    return (hits + 1) / (EXACT_LIMIT + 1), False


def _unpaired_p(base: list[float], other: list[float], rng: random.Random) -> tuple[float, bool]:
    """Two-sided permutation test of "the two groups have the same mean"."""
    pool = base + other
    m = len(other)
    seen = abs(statistics.fmean(other) - statistics.fmean(base))
    edge = 1e-12 * max(1.0, seen)
    total = sum(pool)

    def gap(chosen_sum: float) -> float:
        return abs(chosen_sum / m - (total - chosen_sum) / (len(pool) - m))

    if math.comb(len(pool), m) <= EXACT_LIMIT:
        sums = [sum(pick) for pick in itertools.combinations(pool, m)]
        return sum(gap(s) >= seen - edge for s in sums) / len(sums), True
    hits = sum(gap(sum(rng.sample(pool, m))) >= seen - edge for _ in range(EXACT_LIMIT))
    return (hits + 1) / (EXACT_LIMIT + 1), False


def smallest_p(n_base: int, n_other: int, paired: bool) -> float:
    """A lower bound on the exact two-sided permutation p-value for these group sizes."""
    if paired:
        return float(2 / 2**n_base)
    # Equal groups can be swapped, ensuring a second equally extreme assignment.
    # Unequal groups need not have a matching opposite extreme.
    tails = 2 if n_base == n_other else 1
    return tails / math.comb(n_base + n_other, n_other)


def compare(base: list[float], other: list[float], paired: bool, rng: random.Random) -> dict[str, Any]:
    out: dict[str, Any] = {"difference": statistics.fmean(other) - statistics.fmean(base)}
    out.update({"low": None, "high": None, "p": None, "exact": None, "smallest_p": None, "wins": None})
    if paired:
        differences = [o - b for o, b in zip(other, base, strict=True)]
        out["wins"] = sum(d > 0 for d in differences)
        if len(differences) >= 3:
            means = [statistics.fmean(rng.choices(differences, k=len(differences))) for _ in range(RESAMPLES)]
            out["low"], out["high"] = _interval(means)
            out["p"], out["exact"] = _paired_p(differences, rng)
    elif len(base) >= 3 and len(other) >= 3:
        gaps = [
            statistics.fmean(rng.choices(other, k=len(other)))
            - statistics.fmean(rng.choices(base, k=len(base)))
            for _ in range(RESAMPLES)
        ]
        out["low"], out["high"] = _interval(gaps)
        out["p"], out["exact"] = _unpaired_p(base, other, rng)
    if out["p"] is not None:
        out["smallest_p"] = smallest_p(len(base), len(other), paired)
    return out


def holm(p_values: list[float]) -> list[float]:
    """Holm's correction for several comparisons against the same baseline."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def analyse(data: Any, *, algorithm: str = ALGORITHMS[0]) -> dict[str, Any]:
    if algorithm not in ALGORITHMS:
        raise KernelError(f"choose a statistics algorithm from: {', '.join(ALGORITHMS)}")
    if not isinstance(data, dict) or not isinstance(data.get("runs"), dict) or not data["runs"]:
        raise KernelError(
            'the file must hold one JSON object with "runs": {"method name": [one number per run]}'
        )
    runs = {str(name): _numbers(str(name), values) for name, values in data["runs"].items()}
    paired = data.get("paired", False)
    higher = data.get("higher_is_better", True)
    if not isinstance(paired, bool) or not isinstance(higher, bool):
        raise KernelError('"paired" and "higher_is_better" must be true or false')
    baseline = str(data.get("baseline", next(iter(runs))))
    if baseline not in runs:
        raise KernelError(f'the baseline "{baseline}" is not one of the methods: {", ".join(runs)}')
    if paired and len({len(values) for values in runs.values()}) != 1:
        raise KernelError("paired runs need the same number of runs for every method, in the same order")
    if algorithm == "stable-v2":
        runs = dict(sorted(runs.items()))
    rng = random.Random(SEED)
    out: dict[str, Any] = {
        "metric": str(data.get("metric", "the measure")),
        "higher_is_better": higher,
        "paired": paired,
        "baseline": baseline,
        "level": LEVEL,
        "methods": {name: summary(values, rng) for name, values in runs.items()},
        "comparisons": {},
        "notes": [],
    }
    if algorithm != ALGORITHMS[0]:
        out["algorithm"] = algorithm
    for name, values in runs.items():
        if name != baseline:
            out["comparisons"][name] = compare(runs[baseline], values, paired, rng)
    tested = [name for name, c in out["comparisons"].items() if c["p"] is not None]
    for name, adjusted in zip(tested, holm([out["comparisons"][name]["p"] for name in tested]), strict=True):
        out["comparisons"][name]["p_holm"] = adjusted
    fewest = min(len(values) for values in runs.values())
    if fewest < 3:
        out["notes"].append(
            "A method has fewer than 3 runs. No interval and no test is given for it: one or two runs cannot "
            "show how much the result moves from run to run."
        )
    elif fewest < 5:
        out["notes"].append(
            "A method has fewer than 5 runs. The intervals are rough. Plan more runs if they are cheap."
        )
    for name in tested:
        floor = out["comparisons"][name]["smallest_p"]
        if floor <= 0.05:
            continue
        subject = "" if len(tested) == 1 else f"For {name} against {baseline}: "
        out["notes"].append(
            f"{subject}With this number of runs the exact p-value is at least {floor:.3g}. The test cannot reach 0.05 "
            "whatever the numbers are. Report the difference and its interval, or plan more runs."
        )
    if len(tested) > 1:
        out["notes"].append(
            f"{len(tested)} methods are compared with the same baseline. Use the Holm-corrected p-values for "
            "any statement about which of them differ."
        )
    return out


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4g}"


def report(result: dict[str, Any]) -> str:
    direction = "higher is better" if result["higher_is_better"] else "lower is better"
    kind = "paired runs" if result["paired"] else "independent runs"
    lines = [
        f"{result['metric']} ({direction}; {kind}; {round(result['level'] * 100)}% bootstrap intervals)",
        "",
    ]
    if "algorithm" in result:
        lines.extend([f"Statistics algorithm: {result['algorithm']}.", ""])
    for name, m in result["methods"].items():
        mark = "  (baseline)" if name == result["baseline"] else ""
        lines.append(
            f"  {name}: n={m['n']}, mean {_num(m['mean'])}, sd {_num(m['sd'])}, "
            f"interval {_num(m['low'])} to {_num(m['high'])}{mark}"
        )
    for name, c in result["comparisons"].items():
        better = (c["difference"] > 0) == result["higher_is_better"] and c["difference"] != 0
        word = "better" if better else "the same" if c["difference"] == 0 else "worse"
        line = (
            f"  {name} minus {result['baseline']}: {_num(c['difference'])} ({word}), "
            f"interval {_num(c['low'])} to {_num(c['high'])}"
        )
        if c["p"] is not None:
            how = "exact" if c["exact"] else "by random rearrangement"
            line += f", p={_num(c['p'])} ({how} permutation test)"
            if "p_holm" in c and len(result["comparisons"]) > 1:
                line += f", Holm-corrected p={_num(c['p_holm'])}"
        if c["wins"] is not None:
            line += f"; higher in {c['wins']} of {result['methods'][name]['n']} pairs"
        lines.append(line)
    lines += ["", *[f"Note: {note}" for note in result["notes"]]]
    lines.append(
        "This is arithmetic on the numbers in the file. It becomes a result of the study only when every "
        "number comes from a recorded run. An interval that contains 0 means: no difference was shown."
    )
    return "\n".join(line for line in lines if line is not None)
