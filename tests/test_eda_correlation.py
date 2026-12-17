"""Property tests for pipeline.eda.correlations."""
import math

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.eda import ALL_SERIES, correlations

values = st.floats(min_value=0, max_value=1000, allow_nan=False, allow_infinity=False)
pairs = st.integers(min_value=5, max_value=40).flatmap(
    lambda n: st.tuples(
        st.lists(values, min_size=n, max_size=n),
        st.lists(values, min_size=n, max_size=n),
    )
)


def _daily(x, y):
    idx = pd.date_range("2020-01-01", periods=len(x), freq="D")
    cols = {f"{n}_gwh": np.ones(len(x)) for n in ALL_SERIES}
    cols["wind_gwh"] = np.asarray(x, dtype=float)
    cols["demand_gwh"] = np.asarray(y, dtype=float)
    return pd.DataFrame(cols, index=idx)


def _r(x, y):
    return correlations(_daily(x, y))["pearson_vs_demand"]["wind"]


def _nonconstant(v):
    return np.std(v) > 1e-3


# Feature: v1, Property 10: Correlation invariants
# **Validates: Requirements 5.5**
@settings(max_examples=100, deadline=None)
@given(pairs)
def test_range_symmetry_diagonal(p):
    x, y = p
    if not (_nonconstant(x) and _nonconstant(y)):
        return
    r = _r(x, y)
    assert r is not None and -1 - 1e-9 <= r <= 1 + 1e-9
    assert math.isclose(r, _r(y, x), abs_tol=1e-9)  # symmetry
    assert math.isclose(_r(x, x), 1.0, abs_tol=1e-9)  # unit diagonal


# Feature: v1, Property 10: Correlation invariants
# **Validates: Requirements 5.5**
@settings(max_examples=100, deadline=None)
@given(pairs, st.floats(0.1, 100), st.floats(-100, 100))
def test_scale_and_shift_invariance(p, a, b):
    x, y = p
    if not (_nonconstant(x) and _nonconstant(y)):
        return
    x = np.asarray(x)
    assert math.isclose(_r(x, y), _r(a * x + b, y), abs_tol=1e-6)
    assert math.isclose(_r(x, y), _r(x, a * np.asarray(y) + b), abs_tol=1e-6)
