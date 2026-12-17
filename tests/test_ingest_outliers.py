"""Property test for outlier flagging in pipeline/ingest.py."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.ingest import flag_outliers

ROOT = Path(__file__).resolve().parent.parent

values = st.one_of(
    st.none(),
    st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
)


def reference_flags(arr, iqr_k, z):
    """Independent reference using numpy only. NaN is never flagged."""
    arr = np.asarray(arr, dtype=float)
    valid = arr[~np.isnan(arr)]
    iqr_ref = np.zeros(len(arr), dtype=bool)
    z_ref = np.zeros(len(arr), dtype=bool)
    if len(valid) == 0:
        return iqr_ref, z_ref
    q1, q3 = np.percentile(valid, [25, 75])
    spread = q3 - q1
    with np.errstate(invalid="ignore"):
        iqr_ref = (arr < q1 - iqr_k * spread) | (arr > q3 + iqr_k * spread)
        if len(valid) > 1:
            std = valid.std(ddof=1)
            if std > 0:
                z_ref = np.abs(arr - valid.mean()) / std > z
    return iqr_ref, z_ref


# Feature: caelum, Property 7: Outlier flagging is non-destructive and matches the reference rule
# **Validates: Requirements 3.3, 3.4, 3.5**
@settings(max_examples=300, deadline=None)
@given(
    st.lists(values, min_size=0, max_size=80),
    st.floats(min_value=0.5, max_value=3.0),
    st.floats(min_value=1.0, max_value=4.0),
)
def test_flag_outliers_non_destructive_and_matches_reference(raw, iqr_k, z):
    arr = np.array([np.nan if v is None else v for v in raw], dtype=float)
    idx = pd.date_range("2020-01-01", periods=len(arr), freq="D")
    s = pd.Series(arr, index=idx, dtype=float)
    before = s.copy()

    flags = flag_outliers(s, iqr_k, z)

    # Non-destructive: input values and row count unchanged, output aligned.
    pd.testing.assert_series_equal(s, before)
    assert len(flags) == len(s)
    assert flags.index.equals(s.index)

    iqr_ref, z_ref = reference_flags(arr, iqr_k, z)
    assert flags["iqr"].dtype == bool and flags["z"].dtype == bool
    assert flags["iqr"].to_numpy().tolist() == iqr_ref.tolist()
    assert flags["z"].to_numpy().tolist() == z_ref.tolist()

    # NaN is never flagged, and counts equal the number of true flags.
    nan_mask = np.isnan(arr)
    assert not flags["iqr"].to_numpy()[nan_mask].any()
    assert not flags["z"].to_numpy()[nan_mask].any()
    assert int(flags["iqr"].sum()) == int(iqr_ref.sum())
    assert int(flags["z"].sum()) == int(z_ref.sum())


def test_audit_outlier_counts_equal_flag_sums_in_daily_dataset():
    audit_path = ROOT / "artifacts" / "json" / "cleaning_audit.json"
    daily_path = ROOT / "artifacts" / "csv" / "daily_dataset.csv"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    daily = pd.read_csv(daily_path, index_col=0)
    assert audit["outliers"]
    for name, counts in audit["outliers"].items():
        assert counts["iqr"] == int(daily[f"{name}_iqr_flag"].astype(bool).sum())
        assert counts["zscore"] == int(daily[f"{name}_z_flag"].astype(bool).sum())
