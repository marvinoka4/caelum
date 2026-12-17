"""Feature: v1, Property 12: Splits are a chronological partition.

**Validates: Requirements 6.1, 6.2, 6.5, 9.3**
"""
from dataclasses import replace
from datetime import date, timedelta

import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from pipeline.config import DEFAULT_CONFIG
from pipeline.forecast import split

START = date(2020, 1, 1)


@st.composite
def dataset_and_bounds(draw):
    n = draw(st.integers(min_value=10, max_value=200))
    # Optionally leave gaps so the index is dated but not contiguous.
    keep = draw(st.lists(st.booleans(), min_size=n, max_size=n))
    days = [START + timedelta(days=i) for i, k in enumerate(keep) if k]
    # Rows may extend beyond test_end, boundaries may fall anywhere in or outside the range.
    offs = draw(st.lists(st.integers(-5, n + 5), min_size=3, max_size=3))
    bounds = tuple(START + timedelta(days=o) for o in offs)
    df = pd.DataFrame({"v": range(len(days))}, index=pd.DatetimeIndex(days))
    return df, bounds


def _cfg(b):
    return replace(DEFAULT_CONFIG, train_end=b[0], val_end=b[1], test_end=b[2])


def _expected_nonempty(df, b):
    idx = df.index
    t = pd.Timestamp
    parts = [
        idx[idx <= t(b[0])],
        idx[(idx > t(b[0])) & (idx <= t(b[1]))],
        idx[(idx > t(b[1])) & (idx <= t(b[2]))],
    ]
    return all(len(p) for p in parts)


@settings(max_examples=200, deadline=None)
@given(dataset_and_bounds())
def test_splits_partition_or_raise(data):
    df, b = data
    ordered = b[0] < b[1] < b[2]
    if not (ordered and _expected_nonempty(df, b)):
        with pytest.raises(ValueError):
            split(df, _cfg(b))
        return

    s = split(df, _cfg(b))
    parts = [s.train, s.val, s.test]
    # Disjoint
    sets = [set(p.index) for p in parts]
    assert not (sets[0] & sets[1]) and not (sets[1] & sets[2]) and not (sets[0] & sets[2])
    # Union equals dataset up to test end
    upto = df[df.index <= pd.Timestamp(b[2])]
    assert set().union(*sets) == set(upto.index)
    assert sum(len(p) for p in parts) == len(upto)
    # Chronological order between splits, and within each split
    for p in parts:
        assert p.index.is_monotonic_increasing
    assert s.train.index.max() < s.val.index.min()
    assert s.val.index.max() < s.test.index.min()
    # Boundaries respected
    assert s.train.index.max() <= pd.Timestamp(b[0])
    assert s.val.index.max() <= pd.Timestamp(b[1])
    assert s.test.index.max() <= pd.Timestamp(b[2])


@settings(max_examples=100, deadline=None)
@given(st.integers(0, 400), st.integers(0, 400), st.integers(0, 400))
def test_unordered_or_overlapping_boundaries_raise(a, b_, c):
    if a < b_ < c:
        return
    df = pd.DataFrame({"v": range(500)}, index=pd.date_range(START, periods=500))
    bounds = tuple(START + timedelta(days=o) for o in (a, b_, c))
    with pytest.raises(ValueError):
        split(df, _cfg(bounds))


def test_default_config_splits_on_real_shape():
    idx = pd.date_range("2022-01-01", "2026-03-01")
    s = split(pd.DataFrame({"v": range(len(idx))}, index=idx))
    assert s.train.index.max() == pd.Timestamp(DEFAULT_CONFIG.train_end)
    assert s.test.index.max() == pd.Timestamp(DEFAULT_CONFIG.test_end)
