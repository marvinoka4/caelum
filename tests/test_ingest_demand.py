"""Property test for the demand merge and cross-check in pipeline/ingest.py."""
from __future__ import annotations

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.ingest import merge_demand

START = pd.Timestamp("2015-01-01")
mw_values = st.floats(min_value=1000.0, max_value=60000.0, allow_nan=False, allow_infinity=False)


def _daily(start: pd.Timestamp, values: list[float]) -> pd.DataFrame:
    idx = pd.date_range(start, periods=len(values), freq="D", name="date")
    arr = np.array(values, dtype=float)
    return pd.DataFrame({"demand_mw_mean": arr, "demand_gwh": arr * 24.0 / 1000.0}, index=idx)


@st.composite
def demand_pair(draw):
    n_gen = draw(st.integers(min_value=2, max_value=40))
    offset = draw(st.integers(min_value=0, max_value=n_gen - 1))  # NESO starts inside gen range
    extra = draw(st.integers(min_value=0, max_value=20))  # NESO days after gen ends
    n_neso = (n_gen - offset) + extra
    gen_vals = draw(st.lists(mw_values, min_size=n_gen, max_size=n_gen))
    neso_vals = draw(st.lists(mw_values, min_size=n_neso, max_size=n_neso))
    return _daily(START, gen_vals), _daily(START + pd.Timedelta(days=offset), neso_vals)


# Feature: v1, Property 11: Demand merge and cross-check
# **Validates: Requirements 4.7, 4.8**
@settings(max_examples=200, deadline=None)
@given(demand_pair())
def test_demand_merge_and_cross_check(pair):
    gen, neso = pair
    merged, check = merge_demand(gen, neso)

    # Reference MAPE on overlapping days (NESO is the reference).
    overlap = gen.index.intersection(neso.index)
    ref = (
        (gen.loc[overlap, "demand_mw_mean"] - neso.loc[overlap, "demand_mw_mean"]).abs()
        / neso.loc[overlap, "demand_mw_mean"]
    ).mean()
    assert check["overlap_days"] == len(overlap)
    assert check["mape"] is not None
    assert abs(check["mape"] - ref) <= 1e-12 * max(1.0, abs(ref))

    # After the generation source ends, merged demand equals NESO.
    gen_end = gen.index.max()
    after = neso.index[neso.index > gen_end]
    if len(after):
        pd.testing.assert_series_equal(
            merged.loc[after, "demand_mw_mean"], neso.loc[after, "demand_mw_mean"], check_freq=False
        )
        pd.testing.assert_series_equal(
            merged.loc[after, "demand_gwh"], neso.loc[after, "demand_gwh"], check_freq=False
        )
        assert check["neso_extension_range"]["days"] == len(after)
    else:
        assert check["neso_extension_range"] is None

    # Dates covered by generation keep the generation value.
    pd.testing.assert_series_equal(
        merged.loc[gen.index, "demand_mw_mean"], gen["demand_mw_mean"], check_freq=False
    )


def test_no_overlap_gives_no_mape():
    gen = _daily(START, [1000.0, 2000.0])
    neso = _daily(START + pd.Timedelta(days=5), [3000.0])
    merged, check = merge_demand(gen, neso)
    assert check["overlap_days"] == 0
    assert check["mape"] is None
    assert merged.loc[START + pd.Timedelta(days=5), "demand_mw_mean"] == 3000.0
