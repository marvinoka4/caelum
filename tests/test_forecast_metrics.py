"""Property test for forecast metrics.

Feature: v1, Property 15: Metrics equal the reference and decompose by season
"""
import math

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.config import DEFAULT_CONFIG
from pipeline.forecast import SEASONS, _round, metrics, season_of, seasonal_metrics

_val = st.floats(min_value=0, max_value=1000, allow_nan=False, allow_infinity=False)


@st.composite
def _series(draw):
    n = draw(st.integers(1, 60))
    start = draw(st.dates(min_value=pd.Timestamp("2020-01-01").date(),
                          max_value=pd.Timestamp("2024-12-31").date()))
    dates = pd.date_range(pd.Timestamp(start), periods=n, freq="D")
    a = draw(st.lists(_val, min_size=n, max_size=n))
    p = draw(st.lists(_val, min_size=n, max_size=n))
    return dates, np.array(a), np.array(p)


# Feature: v1, Property 15: Metrics equal the reference and decompose by season
# **Validates: Requirements 7.7, 7.8, 9.4**
@settings(max_examples=200, deadline=None)
@given(_series())
def test_metrics_reference_and_season_decomposition(data):
    dates, a, p = data
    n = len(a)
    m = metrics(a, p)

    # Reference formulas computed with plain Python.
    sse = math.fsum((x - y) ** 2 for x, y in zip(a, p))
    sae = math.fsum(abs(x - y) for x, y in zip(a, p))
    assert math.isclose(m["rmse"], math.sqrt(sse / n), rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(m["mae"], sae / n, rel_tol=1e-9, abs_tol=1e-9)
    assert m["mae"] <= m["rmse"] + 1e-9

    # Sum of squared errors across seasons equals the overall sum.
    sm = seasonal_metrics(dates, a, p)
    assert set(sm) <= set(SEASONS)
    assert sum(v["n"] for v in sm.values()) == n
    season_sse = sum(v["rmse"] ** 2 * v["n"] for v in sm.values())
    assert math.isclose(season_sse, sse, rel_tol=1e-9, abs_tol=1e-6)
    for s, v in sm.items():
        mask = np.array([season_of(d) == s for d in dates])
        assert v["n"] == int(mask.sum())

    # Recomputing from stored (rounded) values reproduces stored metrics.
    nd = DEFAULT_CONFIG.json_precision
    stored = _round({"actual": a.tolist(), "pred": p.tolist(), **m}, nd)
    again = metrics(stored["actual"], stored["pred"])
    tol = 10.0 ** (-nd) * 2
    assert abs(again["rmse"] - stored["rmse"]) <= tol
    assert abs(again["mae"] - stored["mae"]) <= tol
