"""Feature: v1, Property 14: Rolling origins are valid
**Validates: Requirements 7.4**
"""
from datetime import date, timedelta

import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.forecast import rolling_origins


@settings(max_examples=200, deadline=None)
@given(
    n=st.integers(1, 200),
    first=st.dates(date(2015, 1, 1), date(2030, 1, 1)),
    step=st.integers(1, 40),
    horizon=st.integers(1, 40),
)
def test_rolling_origins_valid(n, first, step, horizon):
    # Feature: v1, Property 14: Rolling origins are valid
    idx = pd.date_range(pd.Timestamp(first), periods=n, freq="D")
    origins = rolling_origins(idx, step, horizon)
    for o in origins:
        assert idx[0] <= o.start <= idx[-1]
        assert len(o.dates) == horizon
        assert all(d in idx for d in o.dates)
        # training uses dates < start, so it ends strictly before the origin
        assert (idx[0] - pd.Timedelta(days=1)) < o.start
        assert o.dates[0] >= o.start
        assert all(d >= o.start for d in o.dates)
    for a, b in zip(origins, origins[1:]):
        assert b.start - a.start == pd.Timedelta(days=step)
    # an origin exists exactly when one full horizon fits
    assert (len(origins) > 0) == (n >= horizon)


def test_rolling_origins_example():
    idx = pd.date_range("2024-01-01", periods=10, freq="D")
    o = rolling_origins(idx, 3, 4)
    assert [x.start.date() for x in o] == [date(2024, 1, 1) + timedelta(days=d) for d in (0, 3, 6)]
