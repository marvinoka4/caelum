"""Property test for aggregation consistency across resolutions.

Feature: v1, Property 8: Aggregation consistency across resolutions
**Validates: Requirements 4.2, 5.1, 5.6**
"""
import math

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.eda import ALL_SERIES, annual_totals
from pipeline.ingest import to_monthly


@st.composite
def daily_frames(draw):
    start = pd.Timestamp(draw(st.dates(min_value=pd.Timestamp("2012-01-01").date(),
                                       max_value=pd.Timestamp("2013-12-31").date())))
    n = draw(st.integers(min_value=1, max_value=1100))
    idx = pd.date_range(start, periods=n, freq="D", name="date")
    data = {}
    for name in ALL_SERIES:
        vals = draw(st.lists(st.floats(min_value=0.0, max_value=1000.0, allow_nan=False),
                             min_size=n, max_size=n))
        arr = np.array(vals, dtype=float)
        lead = draw(st.integers(min_value=0, max_value=n))
        arr[:lead] = np.nan
        holes = draw(st.lists(st.integers(min_value=0, max_value=n - 1), max_size=3))
        arr[holes] = np.nan
        data[f"{name}_gwh"] = arr
        data[f"{name}_mw_mean"] = arr * 1000.0 / 24.0
    return pd.DataFrame(data, index=idx)


@settings(max_examples=150, deadline=None)
@given(daily_frames())
def test_aggregation_consistency(daily):
    monthly = to_monthly(daily)
    annual = annual_totals(daily)

    for name in ALL_SERIES:
        s = daily[f"{name}_gwh"]
        # Monthly GWh equals the sum of daily GWh; incomplete months are NaN.
        for ts, value in monthly[f"{name}_gwh"].items():
            days = s[(s.index.year == ts.year) & (s.index.month == ts.month)]
            if days.isna().any():
                assert math.isnan(value)
            else:
                assert math.isclose(value, days.sum(), rel_tol=1e-9, abs_tol=1e-9)

        # Annual totals equal the sum of daily values for complete years only.
        first_valid = s.first_valid_index()
        reported = annual["annual_gwh"][name]
        excluded = {e["year"] for e in annual["excluded_years"][name]}
        for year in range(daily.index.min().year, daily.index.max().year + 1):
            full = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
            vals = s.reindex(full)
            complete = first_valid is not None and full[0] >= first_valid and not vals.isna().any()
            if complete:
                assert str(year) in reported and year not in excluded
                assert math.isclose(reported[str(year)], vals.sum(), rel_tol=1e-9, abs_tol=1e-9)
            else:
                assert str(year) not in reported and year in excluded
