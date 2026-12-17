"""Property tests for resampling and leading gaps in pipeline/ingest.py."""
import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

import tempfile
from dataclasses import replace
from pathlib import Path
from pipeline.config import DEFAULT_CONFIG
from pipeline.ingest import _impute_series, _mask_leading_zeros, run_ingest, to_daily

START = pd.Timestamp("2020-01-01", tz="UTC")
# Positive MW levels with limited precision to keep float error small.
levels = st.floats(min_value=0.0, max_value=50000.0, allow_nan=False, allow_infinity=False)


def _series(start, n_days, minutes, values):
    idx = pd.date_range(start, periods=n_days * 24 * 60 // minutes, freq=f"{minutes}min")
    return pd.DataFrame({"x": values}, index=idx)


# Feature: v1, Property 5: Daily energy is independent of sampling interval
# **Validates: Requirements 2.4, 4.3, 4.4**
@settings(max_examples=100, deadline=None)
@given(st.data(), st.integers(min_value=1, max_value=4))
def test_daily_energy_independent_of_sampling_interval(data, n_days):
    # Piecewise constant profile with one level per 30 minutes, identical at 5 and 30 minutes.
    hourly = data.draw(st.lists(levels, min_size=n_days * 48, max_size=n_days * 48))
    frames = {}
    for minutes in (5, 30):
        values = np.repeat(hourly, 30 // minutes)
        frames[minutes] = to_daily(
            _series(START, n_days, minutes, values), pd.Timedelta(minutes=minutes)
        )
    d5, d30 = frames[5], frames[30]

    assert len(d5) == len(d30) == n_days
    np.testing.assert_allclose(d5["x_mw_mean"], d30["x_mw_mean"], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(d5["x_gwh"], d30["x_gwh"], rtol=1e-9, atol=1e-9)
    for d in (d5, d30):
        np.testing.assert_allclose(d["x_gwh"], d["x_mw_mean"] * 24 / 1000, rtol=1e-12, atol=1e-12)
    # Reference: mean of the half hourly levels for each day.
    expected = np.asarray(hourly).reshape(n_days, 48).mean(axis=1)
    np.testing.assert_allclose(d30["x_mw_mean"], expected, rtol=1e-9, atol=1e-9)


# Feature: v1, Property 6: No imputation before first valid date
# **Validates: Requirements 4.5, 4.6**
@settings(max_examples=100, deadline=None)
@given(
    st.integers(min_value=1, max_value=10),
    st.integers(min_value=1, max_value=10),
    st.sampled_from([5, 30]),
    st.data(),
)
def test_no_imputation_before_first_valid_date(lead_days, valid_days, minutes, data):
    n_days = lead_days + valid_days
    n = n_days * 24 * 60 // minutes
    lead_n = lead_days * 24 * 60 // minutes
    per_day = data.draw(
        st.lists(
            st.floats(min_value=1.0, max_value=50000.0, allow_nan=False),
            min_size=valid_days,
            max_size=valid_days,
        )
    )
    positive = np.repeat(per_day, 24 * 60 // minutes)
    values = np.concatenate([np.full(lead_n, np.nan), positive])
    raw = _series(START, n_days, minutes, values)

    daily = to_daily(raw, pd.Timedelta(minutes=minutes))
    first_valid = START.tz_localize(None).normalize() + pd.Timedelta(days=lead_days)

    before = daily.loc[daily.index < first_valid]
    assert len(before) == lead_days
    assert before["x_mw_mean"].isna().all()
    assert before["x_gwh"].isna().all()
    assert not (before.fillna(-1) == 0).any().any()
    assert daily["x_mw_mean"].first_valid_index() == first_valid
    assert daily.loc[first_valid:, "x_mw_mean"].notna().all()

    # Leading runs are never interpolated by the gap filler either.
    filled, mask, info = _impute_series(daily["x_mw_mean"], max_gap=100)
    assert filled.loc[daily.index < first_valid].isna().all()
    assert not mask.any()
    assert info["leading_missing_days"] == lead_days


# Feature: v1, Property 6: No imputation before first valid date
# **Validates: Requirements 4.5, 4.6**
@settings(max_examples=100, deadline=None)
@given(
    st.integers(min_value=1, max_value=200),
    st.lists(
        st.floats(min_value=0.1, max_value=1000.0, allow_nan=False), min_size=1, max_size=100
    ),
)
def test_leading_zeros_become_nan_not_zero(n_zero, positive):
    idx = pd.date_range(START, periods=n_zero + len(positive), freq="30min")
    gen = pd.DataFrame({"x": [0.0] * n_zero + positive}, index=idx)

    out, info = _mask_leading_zeros(gen, ["x"])

    assert out["x"].iloc[:n_zero].isna().all()
    assert (out["x"].iloc[n_zero:].to_numpy() == np.asarray(positive)).all()
    assert info["x"]["samples_masked"] == n_zero
    assert info["x"]["first_positive_timestamp"] == idx[n_zero].strftime("%Y-%m-%d %H:%M:%S")


# Feature: v1, Property 6: No imputation before first valid date
# **Validates: Requirements 4.5, 4.6**
@settings(max_examples=100, deadline=None)
@given(st.integers(min_value=1, max_value=5), st.integers(min_value=3, max_value=8))
def test_audit_first_valid_date_equals_first_non_null_date(lead_days, valid_days):
    n_days = lead_days + valid_days
    idx = pd.date_range(pd.Timestamp("2021-01-01"), periods=n_days * 48, freq="30min")
    rng = np.random.default_rng(1)
    gen = pd.DataFrame({"timestamp": idx.strftime("%Y-%m-%d %H:%M:%S")})
    for col in ("demand", "wind", "solar", "hydro", "biomass"):
        gen[col] = rng.uniform(100.0, 1000.0, len(idx))
    gen.loc[: lead_days * 48 - 1, "wind"] = np.nan
    neso = pd.DataFrame(
        {
            "SETTLEMENT_DATE": np.repeat(
                [(idx[0] + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in range(n_days)], 48
            ),
            "SETTLEMENT_PERIOD": np.tile(np.arange(1, 49), n_days),
            "ND": rng.uniform(15000.0, 40000.0, n_days * 48),
        }
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        gen.to_csv(tmp / "gen.csv", index=False)
        neso.to_csv(tmp / "neso.csv", index=False)
        cfg = replace(
            DEFAULT_CONFIG,
            gen_csv=tmp / "gen.csv",
            neso_csv=tmp / "neso.csv",
            artifacts_dir=tmp / "artifacts",
        )
        res = run_ingest(cfg)
    wind = res.daily["wind_mw_mean"]
    first = wind.first_valid_index()
    assert res.audit["first_valid"]["wind"] == first.strftime("%Y-%m-%d")
    assert first == res.daily.index.min() + pd.Timedelta(days=lead_days)
    assert wind.loc[: first - pd.Timedelta(days=1)].isna().all()
    assert res.daily["wind_gwh"].loc[: first - pd.Timedelta(days=1)].isna().all()
    assert res.audit["missing"]["daily"]["wind"]["before_first_valid"] == lead_days
