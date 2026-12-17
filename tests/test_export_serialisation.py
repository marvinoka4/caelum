"""Property tests for deterministic JSON serialisation."""
import json
import random
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from pipeline.export import dump_json

PRECISION = 4
finite = st.floats(allow_nan=False, allow_infinity=False, min_value=-1e9, max_value=1e9)
scalars = st.one_of(st.integers(-10**9, 10**9), finite, st.text(max_size=8), st.booleans(), st.none())
structures = st.recursive(
    scalars,
    lambda c: st.one_of(st.lists(c, max_size=4), st.dictionaries(st.text(max_size=6), c, max_size=4)),
    max_leaves=15,
)
bad = st.sampled_from([float("nan"), float("inf"), float("-inf")])


def _dump(obj, name="o.json"):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / name
        dump_json(obj, p, PRECISION)
        return p.read_bytes()


def _shuffled(x, rng):
    if isinstance(x, dict):
        items = [(k, _shuffled(v, rng)) for k, v in x.items()]
        rng.shuffle(items)
        return dict(items)
    if isinstance(x, list):
        return [_shuffled(v, rng) for v in x]
    return x


def _sorted_keys(x):
    if isinstance(x, dict):
        assert list(x) == sorted(x)
        for v in x.values():
            _sorted_keys(v)
    elif isinstance(x, list):
        for v in x:
            _sorted_keys(v)


def _close(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            _close(a[k], b[k])
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            _close(x, y)
    elif isinstance(a, bool) or a is None or isinstance(a, (str, int)):
        assert a == b
    else:
        assert abs(a - b) <= 0.5 * 10 ** -PRECISION + 1e-12


# Feature: v1, Property 18: Serialisation is deterministic, sorted, rounded and finite
# **Validates: Requirements 8.4, 8.5, 9.2**
@settings(max_examples=100, deadline=None)
@given(obj=structures, seed=st.integers(0, 1000))
def test_deterministic_sorted_rounded(obj, seed):
    first = _dump(obj)
    assert first == _dump(obj)
    assert first == _dump(_shuffled(obj, random.Random(seed)))
    assert first.endswith(b"\n")
    parsed = json.loads(first)
    _sorted_keys(parsed)
    _close(obj, parsed)


# Feature: v1, Property 18: Serialisation is deterministic, sorted, rounded and finite
# **Validates: Requirements 8.4, 8.5, 9.2**
@settings(max_examples=100, deadline=None)
@given(obj=structures, value=bad, wrap=st.booleans())
def test_rejects_nan_and_infinity(obj, value, wrap):
    payload = {"x": [obj, value]} if wrap else [value, obj]
    with pytest.raises(ValueError):
        _dump(payload)
