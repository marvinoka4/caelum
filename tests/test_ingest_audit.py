"""Property tests for audit counts and missing column reporting in pipeline/ingest.py."""
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from pipeline.config import DEFAULT_CONFIG
from pipeline.ingest import GEN_SERIES, load_sources, run_ingest

GEN_REQUIRED = ["timestamp", "demand", *GEN_SERIES]
NESO_REQUIRED = ["SETTLEMENT_DATE", "SETTLEMENT_PERIOD", "ND"]
START = pd.Timestamp("2021-01-01")  # winter, no clock change in the window


def _write_sources(directory: Path, n_days: int, gap_start: int, gap_len: int, nan_cells: dict):
    """Write a generation and NESO file of n_days days at 30 minute resolution.

    Wind is set to NaN for whole days gap_start .. gap_start + gap_len - 1 (interior).
    nan_cells maps a column to extra row positions set to NaN (not on gap days).
    """
    idx = pd.date_range(START, periods=n_days * 48, freq="30min")
    rng = np.random.default_rng(0)
    gen = pd.DataFrame({"timestamp": idx.strftime("%Y-%m-%d %H:%M:%S")})
    for col in ("demand", *GEN_SERIES):
        gen[col] = rng.uniform(100.0, 1000.0, len(idx))
    day_no = np.arange(len(idx)) // 48
    gen.loc[(day_no >= gap_start) & (day_no < gap_start + gap_len), "wind"] = np.nan
    for col, rows in nan_cells.items():
        gen.loc[list(rows), col] = np.nan

    neso = pd.DataFrame(
        {
            "SETTLEMENT_DATE": np.repeat(
                [(START + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in range(n_days)], 48
            ),
            "SETTLEMENT_PERIOD": np.tile(np.arange(1, 49), n_days),
            "ND": rng.uniform(15000.0, 40000.0, n_days * 48),
        }
    )
    gen_path, neso_path = directory / "gen.csv", directory / "neso.csv"
    gen.to_csv(gen_path, index=False)
    neso.to_csv(neso_path, index=False)
    return gen, gen_path, neso_path


@st.composite
def injected_case(draw):
    n_days = draw(st.integers(min_value=8, max_value=14))
    gap_len = draw(st.integers(min_value=0, max_value=3))
    gap_start = draw(st.integers(min_value=2, max_value=n_days - gap_len - 2))
    # Extra isolated missing cells on non gap days, kept off the first and last day so that
    # no day falls below coverage and no extra day is imputed.
    n_extra = draw(st.integers(min_value=0, max_value=3))
    rows = st.integers(min_value=48, max_value=(n_days - 1) * 48 - 1).filter(
        lambda r: not (gap_start <= r // 48 < gap_start + gap_len)
    )
    cells = {}
    for col in draw(st.lists(st.sampled_from(["solar", "hydro", "biomass", "demand"]), max_size=n_extra)):
        cells.setdefault(col, set()).add(draw(rows))
    return n_days, gap_start, gap_len, cells


# Feature: caelum, Property 3: Audit counts match injected data
# **Validates: Requirements 1.4, 3.1, 3.2**
@settings(max_examples=100, deadline=None)
@given(injected_case())
def test_audit_counts_match_injected_data(case):
    n_days, gap_start, gap_len, cells = case
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        gen, gen_path, neso_path = _write_sources(tmp, n_days, gap_start, gap_len, cells)
        cfg = replace(
            DEFAULT_CONFIG, gen_csv=gen_path, neso_csv=neso_path, artifacts_dir=tmp / "artifacts"
        )
        audit = run_ingest(cfg).audit

    n_rows = n_days * 48
    gen_src = audit["sources"]["generation"]
    assert gen_src["rows"] == n_rows
    assert gen_src["first_timestamp"] == gen["timestamp"].iloc[0]
    assert gen_src["last_timestamp"] == gen["timestamp"].iloc[-1]
    assert audit["sources"]["demand"]["rows"] == n_rows

    raw = audit["missing"]["raw"]["generation"]
    for col in ("demand", *GEN_SERIES):
        expected = int(gen[col].isna().sum())
        assert raw[col] == expected
    assert raw["wind"] == gap_len * 48
    assert all(v == 0 for v in audit["missing"]["raw"]["demand"].values())

    # Whole missing days in the interior are within the imputation limit and all filled.
    assert audit["imputed"]["wind"]["count"] == gap_len
    for col in ("solar", "hydro", "biomass", "demand"):
        assert audit["imputed"][col]["count"] == 0


# Feature: caelum, Property 4: Missing column is reported
# **Validates: Requirements 1.3**
@settings(max_examples=100, deadline=None)
@given(
    st.sampled_from(
        [("gen", c) for c in GEN_REQUIRED] + [("neso", c) for c in NESO_REQUIRED]
    )
)
def test_missing_column_is_reported(which_col):
    which, col = which_col
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        gen, gen_path, neso_path = _write_sources(tmp, 8, 3, 0, {})
        target = gen_path if which == "gen" else neso_path
        df = pd.read_csv(target).drop(columns=[col])
        df.to_csv(target, index=False)
        cfg = replace(DEFAULT_CONFIG, gen_csv=gen_path, neso_csv=neso_path, artifacts_dir=tmp / "a")
        with pytest.raises(ValueError) as exc:
            load_sources(cfg)
    assert col in str(exc.value)
