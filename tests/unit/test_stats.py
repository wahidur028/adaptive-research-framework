"""The calculator for the numbers of repeated runs (`arf stats`). Written with the code, against values worked out by hand."""

import json
import math
import random
import subprocess
import sys
from pathlib import Path

import pytest

from arf_kernel import stats
from arf_kernel.kernel import KernelError

ARF = [sys.executable, str(Path(__file__).resolve().parents[2] / "plugin" / "bin" / "arf")]
FIVE = {"bm25": [0.61, 0.63, 0.60, 0.62, 0.61], "dense": [0.66, 0.65, 0.67, 0.64, 0.66]}


def test_mean_and_spread_are_the_textbook_ones() -> None:
    got = stats.analyse({"runs": {"a": [1, 2, 3, 4, 5]}})["methods"]["a"]
    assert got["n"] == 5 and got["mean"] == 3.0
    assert got["sd"] == pytest.approx(math.sqrt(2.5))
    assert got["low"] <= 3.0 <= got["high"] and got["low"] >= 1 and got["high"] <= 5


def test_the_exact_paired_test_gives_the_value_worked_out_by_hand() -> None:
    five = stats.analyse({"paired": True, "runs": FIVE})["comparisons"]["dense"]
    assert five["difference"] == pytest.approx(0.042)
    assert five["p"] == pytest.approx(2 / 32) and five["exact"] is True and five["wins"] == 5
    assert five["low"] > 0 and five["low"] <= 0.042 <= five["high"]
    six = stats.analyse({"paired": True, "runs": {"a": [1, 1, 1, 1, 1, 1], "b": [2, 3, 2, 3, 2, 3]}})
    assert six["comparisons"]["b"]["p"] == pytest.approx(2 / 64)
    mixed = stats.analyse({"paired": True, "runs": {"a": [0, 0, 0], "b": [3, 1, -1]}})["comparisons"]["b"]
    # The eight sums of +-3 +-1 +-1 are 5, 3, 3, 1, -1, -3, -3, -5. Six of them are as far from 0 as the seen sum of 3.
    assert mixed["p"] == pytest.approx(6 / 8) and mixed["wins"] == 2


def test_the_exact_unpaired_test_gives_the_value_worked_out_by_hand() -> None:
    got = stats.analyse({"runs": {"a": [1, 2, 3], "b": [4, 5, 6]}})["comparisons"]["b"]
    assert got["difference"] == 3.0 and got["exact"] is True
    assert got["p"] == pytest.approx(2 / 20), "of the 20 ways to choose 3 of 6, two are this far apart"
    assert got["wins"] is None


def test_it_says_when_the_number_of_runs_cannot_reach_point_zero_five() -> None:
    assert stats.smallest_p(5, 5, True) == 0.0625 and stats.smallest_p(6, 6, True) == 0.03125
    assert stats.smallest_p(3, 3, False) == 0.1
    five = stats.analyse({"paired": True, "runs": FIVE})
    assert any("cannot reach 0.05" in note for note in five["notes"])
    six = stats.analyse({"paired": True, "runs": {"a": [1, 1, 1, 1, 1, 1], "b": [2, 3, 2, 3, 2, 3]}})
    assert not any("cannot reach" in note for note in six["notes"])


def test_fewer_than_three_runs_get_no_interval_and_no_test() -> None:
    got = stats.analyse({"paired": True, "runs": {"a": [1.0, 2.0], "b": [2.0, 4.0]}})
    assert got["methods"]["a"]["low"] is None and got["methods"]["a"]["sd"] is not None
    assert got["comparisons"]["b"]["p"] is None and got["comparisons"]["b"]["low"] is None
    assert got["comparisons"]["b"]["difference"] == 1.5
    apart = stats.analyse({"runs": {"a": [1.0, 2.0], "b": [3.0, 4.0, 5.0]}})["comparisons"]["b"]
    assert apart["p"] is None and apart["low"] is None, "two unpaired runs get no test either"
    assert any("fewer than 3 runs" in note for note in got["notes"])
    one = stats.analyse({"runs": {"a": [1.0]}})
    assert one["methods"]["a"]["sd"] is None
    assert "n/a" in stats.report(one)


def test_several_comparisons_get_holm_corrected_values() -> None:
    assert stats.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert stats.holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])
    assert stats.holm([]) == []
    got = stats.analyse({"paired": True, "runs": {**FIVE, "none": [0.38, 0.41, 0.39, 0.40, 0.38]}})
    assert got["comparisons"]["dense"]["p_holm"] == pytest.approx(0.125)
    assert any("Holm" in note for note in got["notes"])
    assert "Holm-corrected" in stats.report(got)
    assert "Holm-corrected" not in stats.report(stats.analyse({"paired": True, "runs": FIVE}))


def test_the_same_input_gives_the_same_output_every_time() -> None:
    one, two = random.Random(1), random.Random(2)
    runs = {"a": [one.random() for _ in range(20)], "b": [two.random() for _ in range(20)]}
    assert len(set(runs["a"])) == 20, "the test data really varies"
    many = {"paired": True, "runs": runs}
    first, second = stats.analyse(many), stats.analyse(many)
    assert first == second
    assert first["comparisons"]["b"]["exact"] is False and 0 < first["comparisons"]["b"]["p"] <= 1
    unpaired = {"runs": {"a": [float(i) for i in range(12)], "b": [float(i) + 0.5 for i in range(12)]}}
    assert stats.analyse(unpaired)["comparisons"]["b"]["exact"] is False
    assert stats.report(stats.analyse(many)) == stats.report(stats.analyse(many))


def test_no_difference_is_called_no_difference() -> None:
    got = stats.analyse({"paired": True, "runs": {"a": [1, 2, 3, 4], "b": [1, 2, 3, 4]}})
    assert got["comparisons"]["b"]["p"] == 1.0 and got["comparisons"]["b"]["difference"] == 0
    assert "(the same)" in stats.report(got)
    noisy = stats.analyse({"paired": True, "runs": {"a": [1, 2, 3, 4, 5, 6], "b": [2, 1, 4, 3, 6, 5]}})
    assert noisy["comparisons"]["b"]["low"] < 0 < noisy["comparisons"]["b"]["high"], (
        "an interval that includes 0"
    )


def test_better_follows_the_direction_of_the_measure() -> None:
    loss = {
        "higher_is_better": False,
        "paired": True,
        "runs": {"old": [2.0, 2.1, 2.2], "new": [1.5, 1.6, 1.7]},
    }
    assert "(better)" in stats.report(stats.analyse(loss)) and "lower is better" in stats.report(
        stats.analyse(loss)
    )
    loss["higher_is_better"] = True
    assert "(worse)" in stats.report(stats.analyse(loss))


def test_the_baseline_is_the_named_one_or_the_first() -> None:
    assert stats.analyse({"runs": FIVE})["baseline"] == "bm25"
    named = stats.analyse({"baseline": "dense", "paired": True, "runs": FIVE})
    assert list(named["comparisons"]) == ["bm25"] and named["comparisons"]["bm25"][
        "difference"
    ] == pytest.approx(-0.042)


@pytest.mark.parametrize(
    "bad",
    [
        {},
        [],
        {"runs": {}},
        {"runs": {"a": []}},
        {"runs": {"a": "1,2,3"}},
        {"runs": {"a": [1, "2"]}},
        {"runs": {"a": [1, True]}},
        {"runs": {"a": [1, float("nan")]}},
        {"runs": {"a": [1, float("inf")]}},
        {"runs": {"a": [1, 2], "b": [1, 2, 3]}, "paired": True},
        {"runs": {"a": [1, 2]}, "paired": "yes"},
        {"runs": {"a": [1, 2]}, "baseline": "b"},
    ],
)
def test_input_that_is_not_numbers_is_refused(bad: object) -> None:
    with pytest.raises(KernelError):
        stats.analyse(bad)


def test_unpaired_methods_may_have_different_numbers_of_runs() -> None:
    got = stats.analyse({"runs": {"a": [1, 2, 3], "b": [2, 3, 4, 5]}})
    assert got["methods"]["b"]["n"] == 4 and got["comparisons"]["b"]["p"] is not None


def test_the_command_works_anywhere_and_writes_nothing(tmp_path: Path) -> None:
    (tmp_path / "n.json").write_text(
        json.dumps({"metric": "exact match", "paired": True, "runs": FIVE}), encoding="utf-8"
    )
    out = subprocess.run([*ARF, "stats", "n.json"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr
    assert (
        "dense minus bm25: 0.042 (better)" in out.stdout and "p=0.0625 (exact permutation test)" in out.stdout
    )
    assert "only when every number comes from a recorded run" in out.stdout
    as_json = subprocess.run(
        [*ARF, "stats", "n.json", "--json"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert json.loads(as_json.stdout)["comparisons"]["dense"]["wins"] == 5
    assert sorted(p.name for p in tmp_path.iterdir()) == ["n.json"], "the calculator leaves no file behind"
    (tmp_path / "bad.json").write_text("not json", encoding="utf-8")
    for name in ("bad.json", "missing.json"):
        bad = subprocess.run([*ARF, "stats", name], cwd=tmp_path, capture_output=True, text=True, check=False)
        assert bad.returncode != 0 and "cannot read the numbers" in bad.stderr
