"""Property test for renewable share and seasonal statistics in pipeline/eda.py."""
import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.eda import ALL_SERIES, renewable_share, seasonal_stats

# Feature: v1, Property 9: Share and seasonal statistics match the reference calculation



@st.composite
def daily_frames(draw):
    """Complete calendar years of daily data with positive demand."""
    start_year = draw(st.integers(2015, 2022))
    n_years = draw(st.integers(1, 2))
    idx = pd.date_range(f"{start_year}-01-01", f"{start_year + n_years - 1}-12-31", freq="D")
    n = len(idx)
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    scale = draw(st.floats(1.0, 500.0))
    data = {}
    for name in ALL_SERIES:
        if name == "demand":
            data[f"{name}_gwh"] = rng.uniform(1.0, 2.0, n) * scale
        else:
            data[f"{name}_gwh"] = rng.uniform(0.0, 1.0, n) * scale
    df = pd.DataFrame(data, index=idx)
    df.index.name = "date"
    return df


def _monthly(daily):
    m = daily[["total_renewables_gwh", "demand_gwh"]].resample("MS").sum()
    m.index.name = "month"
    return m


@settings(max_examples=100, deadline=None)
@given(daily=daily_frames())
def test_share_and_seasonal_match_reference(daily):
    """**Validates: Requirements 5.2, 5.3**"""
    monthly = _monthly(daily)
    share = renewable_share(daily, monthly)

    # Monthly share = renewable GWh / demand GWh for each month.
    assert share["monthly"]["month"] == [d.strftime("%Y-%m") for d in monthly.index]
    expected = (monthly["total_renewables_gwh"] / monthly["demand_gwh"]).to_numpy()
    np.testing.assert_allclose(share["monthly"]["share"], expected, rtol=1e-9, atol=1e-12)

    # Annual share = annual renewable GWh / annual demand GWh.
    for year, val in share["annual"].items():
        rows = daily[daily.index.year == int(year)]
        ref = rows["total_renewables_gwh"].sum() / rows["demand_gwh"].sum()
        np.testing.assert_allclose(val, ref, rtol=1e-9, atol=1e-12)
    assert set(share["annual"]) == {str(y) for y in daily.index.year.unique()}

    # Seasonal mean and sample std equal a direct grouping of the same rows.
    stats = seasonal_stats(daily)
    for name in ALL_SERIES:
        col = daily[f"{name}_gwh"]
        for label, months in (("winter", {12, 1, 2}), ("summer", {6, 7, 8})):
            vals = col[[m in months for m in daily.index.month]].to_numpy()
            got = stats[name][label]
            assert got["n_days"] == len(vals)
            if len(vals):
                np.testing.assert_allclose(got["mean_gwh"], vals.mean(), rtol=1e-9, atol=1e-9)
            if len(vals) > 1:
                np.testing.assert_allclose(got["std_gwh"], vals.std(ddof=1), rtol=1e-9, atol=1e-9)
