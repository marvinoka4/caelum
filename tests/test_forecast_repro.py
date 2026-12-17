"""Property test for seeded reproducibility.
Feature: v1, Property 17: Seeded runs are reproducible
**Validates: Requirements 7.13**
"""
import dataclasses

import numpy as np
import pandas as pd
from hypothesis import HealthCheck, given, settings, strategies as st

from pipeline.config import DEFAULT_CONFIG
from pipeline.forecast import fit_predict


@st.composite
def seed_and_series(draw):
    seed = draw(st.integers(min_value=0, max_value=2**31 - 1))
    n = draw(st.integers(min_value=60, max_value=120))
    vals = draw(st.lists(st.floats(min_value=0, max_value=1000, allow_nan=False,
                                   allow_infinity=False), min_size=n, max_size=n))
    idx = pd.date_range("2022-01-01", periods=n, freq="D", tz="UTC")
    return seed, pd.Series(vals, index=idx)


# Feature: v1, Property 17: Seeded runs are reproducible
@settings(max_examples=10, deadline=None, derandomize=True,
          suppress_health_check=list(HealthCheck))
@given(seed_and_series())
def test_seeded_runs_identical(data):
    seed, series = data
    cfg = dataclasses.replace(DEFAULT_CONFIG, seed=seed)
    for model in ("lightgbm", "seasonal_naive"):
        a = fit_predict(model, series, 7, cfg)
        b = fit_predict(model, series, 7, cfg)
        np.testing.assert_array_equal(a, b)
