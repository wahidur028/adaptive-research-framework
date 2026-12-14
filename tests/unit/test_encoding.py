"""The canonical encoding: one value, one byte string (assumption A2)."""

import random

import pytest

from arf_kernel.encoding import MAX_INT, EncodingError, decode, encode


def test_key_order_does_not_change_the_bytes() -> None:
    assert encode({"a": 1, "b": 2}) == encode({"b": 2, "a": 1}) == b'{"a":1,"b":2}'


def test_fields_cannot_run_together() -> None:
    # Plain concatenation would make these two records equal.
    assert encode(["ab", "c"]) != encode(["a", "bc"])


def test_true_and_one_are_different() -> None:
    assert encode(True) != encode(1)
    assert encode({"x": False}) != encode({"x": 0})


@pytest.mark.parametrize("bad", [0.1, [1.5], {"x": float("nan")}, {"x": {"y": 2.0}}])
def test_floats_are_refused(bad: object) -> None:
    with pytest.raises(EncodingError):
        encode(bad)


@pytest.mark.parametrize("bad", [MAX_INT + 1, -MAX_INT - 1])
def test_integers_outside_the_safe_range_are_refused(bad: int) -> None:
    with pytest.raises(EncodingError):
        encode(bad)


def test_the_safe_range_ends_are_accepted() -> None:
    assert decode(encode([MAX_INT, -MAX_INT])) == [MAX_INT, -MAX_INT]


@pytest.mark.parametrize("bad", [{"é": 1}, {1: "x"}, {"ok": {"ключ": 1}}])
def test_keys_must_be_ascii_strings(bad: object) -> None:
    with pytest.raises(EncodingError):
        encode(bad)


@pytest.mark.parametrize("bad", [b"x", (1, 2), {1, 2}, object()])
def test_other_types_are_refused(bad: object) -> None:
    with pytest.raises(EncodingError):
        encode(bad)


def test_non_ascii_text_values_are_kept() -> None:
    assert decode(encode({"name": "이흥노 연구실"})) == {"name": "이흥노 연구실"}


@pytest.mark.parametrize(
    "raw",
    [
        b'{"b":1,"a":2}',  # keys out of order
        b'{"a": 1}',  # extra space
        b'{"a":1,"a":2}',  # duplicate key
        b'{"a":1.0}',  # float
        b'{"a":NaN}',  # constant
        b"\xff",  # not UTF-8
        b"{",  # not JSON
    ],
)
def test_decode_refuses_bytes_that_are_not_canonical(raw: bytes) -> None:
    with pytest.raises(EncodingError):
        decode(raw)


def _random_value(rng: random.Random, depth: int = 0) -> object:
    kind = rng.randrange(7 if depth < 3 else 5)
    if kind == 0:
        return None
    if kind == 1:
        return rng.random() < 0.5
    if kind == 2:
        return rng.randint(-MAX_INT, MAX_INT)
    if kind in (3, 4):
        return "".join(rng.choice('ab"\\ \n한é0') for _ in range(rng.randrange(6)))
    if kind == 5:
        return [_random_value(rng, depth + 1) for _ in range(rng.randrange(4))]
    return {
        rng.choice("abcdef") * rng.randint(1, 2): _random_value(rng, depth + 1)
        for _ in range(rng.randrange(4))
    }


def _same(a: object, b: object) -> bool:
    """Equality that keeps True apart from 1."""
    if type(a) is not type(b):
        return False
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return a == b


def test_round_trip_on_random_values() -> None:
    rng = random.Random(20261129)
    for _ in range(5000):
        value = _random_value(rng)
        assert _same(decode(encode(value)), value)
