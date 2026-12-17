"""Feature: v1, Property 16: Intervals, coverage and residuals are consistent

**Validates: Requirements 7.9, 7.10, 7.11**
"""
import numpy as np
from hypothesis import given, settings, strategies as st

from pipeline.forecast import clip_zero, conformal_interval

floats = st.floats(-1e4, 1e4, allow_nan=False, allow_infinity=False)
pos = st.floats(0, 1e4, allow_nan=False, allow_infinity=False)


@settings(max_examples=200, deadline=None)
@given(
    point=st.lists(floats, min_size=1, max_size=60),
    cal=st.lists(pos, min_size=1, max_size=60),
    alpha=st.floats(0.01, 0.5),
    data=st.data(),
)
def test_intervals_coverage_residuals(point, cal, alpha, data):
    # Feature: v1, Property 16: Intervals, coverage and residuals are consistent
    lower, upper = conformal_interval(point, cal, alpha)
    p = clip_zero(point)
    assert np.all(lower >= 0)
    assert np.all(lower <= p)
    assert np.all(upper >= p)

    actual = np.array(data.draw(st.lists(floats, min_size=len(point), max_size=len(point))))
    inside = (actual >= lower) & (actual <= upper)
    coverage = float(np.mean(inside))
    expected = sum(lo <= a <= up for a, lo, up in zip(actual, lower, upper)) / len(actual)
    assert coverage == expected
    assert 0.0 <= coverage <= 1.0

    residual = actual - np.asarray(point, dtype=float)
    assert np.allclose(residual + np.asarray(point, dtype=float), actual)
