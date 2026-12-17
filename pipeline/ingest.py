"""Ingestion and cleaning of the generation and NESO demand source files.

Outputs the Daily_Dataset, Monthly_Dataset and the Cleaning_Audit. All dates are UTC.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.config import DEFAULT_CONFIG, Config

# Generation columns in the generation source, in output order.
GEN_SERIES = ("wind", "solar", "hydro", "biomass")
RENEWABLE_PARTS = GEN_SERIES
# All series carried in the Daily_Dataset, in output order.
SERIES = GEN_SERIES + ("total_renewables", "demand")
TS_COL = "timestamp"
DEMAND_SOURCE_COL = "demand"
HOURS_PER_DAY = 24.0


@dataclass(frozen=True)
class IngestResult:
    daily: pd.DataFrame
    monthly: pd.DataFrame
    audit: dict


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _require_columns(df: pd.DataFrame, columns, path: Path) -> None:
    for col in columns:
        if col not in df.columns:
            raise ValueError(f"Required column '{col}' is missing from file '{path.name}'")


def to_utc(df: pd.DataFrame, ts_col: str) -> pd.DataFrame:
    """Return a copy of df with ts_col as timezone aware UTC.

    Timestamps with an offset are converted to the same instant in UTC. Naive
    timestamps are taken to be UTC already.
    """
    out = df.copy()
    out[ts_col] = pd.to_datetime(out[ts_col], utc=True)
    return out


def neso_timestamps(dates: pd.Series, periods: pd.Series) -> pd.Series:
    """UTC start time of each half hourly settlement period.

    Period 1 starts at 00:00 UK local time on the settlement date. Local midnight
    is converted to UTC first and 30 minutes times (period - 1) is added, so days
    with 46 or 50 periods at clock changes map to the correct instants.
    """
    local_midnight = pd.to_datetime(dates).dt.tz_localize("Europe/London")
    base = local_midnight.dt.tz_convert("UTC")
    return base + pd.to_timedelta((periods.astype(int) - 1) * 30, unit="min")


def _file_facts(df: pd.DataFrame, columns: list[str], interval: pd.Timedelta) -> dict:
    ts = df[TS_COL]
    return {
        "columns": columns,
        "rows": int(len(df)),
        "first_timestamp": ts.min().strftime("%Y-%m-%d %H:%M:%S"),
        "last_timestamp": ts.max().strftime("%Y-%m-%d %H:%M:%S"),
        "granularity": f"{int(interval.total_seconds() // 60)}min",
    }


def load_sources(cfg: Config) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Load both raw files. Returns generation frame, NESO frame and file facts.

    Both frames carry a UTC `timestamp` column.
    """
    for path in (cfg.gen_csv, cfg.neso_csv):
        if not Path(path).is_file():
            raise FileNotFoundError(f"Source file not found: {Path(path).name}")

    gen = pd.read_csv(cfg.gen_csv, skipinitialspace=True)
    gen.columns = [str(c).strip() for c in gen.columns]
    gen_columns = list(gen.columns)
    _require_columns(gen, [cfg.gen_timestamp_col, DEMAND_SOURCE_COL, *GEN_SERIES], cfg.gen_csv)
    if cfg.gen_timestamp_col != TS_COL:
        gen = gen.rename(columns={cfg.gen_timestamp_col: TS_COL})
    gen = to_utc(gen, TS_COL)

    neso = pd.read_csv(cfg.neso_csv, skipinitialspace=True)
    neso.columns = [str(c).strip() for c in neso.columns]
    neso_columns = list(neso.columns)
    _require_columns(
        neso, [cfg.neso_date_col, cfg.neso_period_col, cfg.neso_demand_col], cfg.neso_csv
    )
    periods = pd.to_numeric(neso[cfg.neso_period_col], errors="raise")
    if not periods.between(1, 50).all():
        raise ValueError(
            f"Settlement period outside 1 to 50 in file '{Path(cfg.neso_csv).name}'"
        )
    neso[TS_COL] = neso_timestamps(neso[cfg.neso_date_col], periods)

    facts = {
        "generation": _file_facts(gen, gen_columns, infer_interval(pd.DatetimeIndex(gen[TS_COL]))),
        "demand": _file_facts(neso, neso_columns, infer_interval(pd.DatetimeIndex(neso[TS_COL]))),
    }
    return gen, neso, facts


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------

def drop_duplicates(df: pd.DataFrame, rule: str = "last") -> tuple[pd.DataFrame, int]:
    """Keep one row per index timestamp. df is indexed by timestamp.

    Returns the frame sorted by timestamp and the number of rows removed.
    """
    if rule not in ("first", "last"):
        raise ValueError(f"Unknown duplicate rule '{rule}'")
    keep = df[~df.index.duplicated(keep=rule)]
    keep = keep.sort_index(kind="stable")
    return keep, int(len(df) - len(keep))


def infer_interval(index: pd.DatetimeIndex) -> pd.Timedelta:
    """Modal gap between consecutive timestamps, rounded to whole minutes."""
    idx = pd.DatetimeIndex(index).sort_values().unique()
    if len(idx) < 2:
        raise ValueError("Need at least two distinct timestamps to infer an interval")
    gaps = pd.Series(idx[1:] - idx[:-1]).dt.round("min")
    mode = gaps.mode().iloc[0]
    if mode <= pd.Timedelta(0):
        mode = pd.Timedelta(minutes=1)
    return mode


def to_daily(df: pd.DataFrame, interval: pd.Timedelta, min_coverage: float = 0.9) -> pd.DataFrame:
    """Aggregate sub daily samples (UTC index) into UTC daily values.

    Samples are first averaged onto a regular grid of `interval`, so irregular
    sampling does not weight the day. For each column the output has
    `<col>_mw_mean` (mean of the grid values) and `<col>_gwh`
    (mean MW * 24 / 1000). A day with less than `min_coverage` of its grid slots
    populated is set to NaN. Days are returned as a tz naive date index.
    """
    minutes = int(round(interval.total_seconds() / 60))
    grid = df.resample(f"{minutes}min").mean()
    daily_mean = grid.resample("D").mean()
    counts = grid.resample("D").count()
    expected = HOURS_PER_DAY * 60 / minutes
    coverage = counts / expected
    daily_mean = daily_mean.where(coverage >= min_coverage)
    out = pd.DataFrame(index=daily_mean.index)
    for col in df.columns:
        out[f"{col}_mw_mean"] = daily_mean[col]
        out[f"{col}_gwh"] = daily_mean[col] * HOURS_PER_DAY / 1000.0
    out.index = out.index.tz_localize(None).normalize()
    out.index.name = "date"
    return out


def flag_outliers(s: pd.Series, iqr_k: float, z: float) -> pd.DataFrame:
    """Flag outliers by the IQR rule and the z-score rule. Values are untouched.

    IQR rule: outside [Q1 - k*IQR, Q3 + k*IQR]. z-score rule: |x - mean| / std > z,
    with the sample standard deviation (ddof=1). NaN is never flagged.
    """
    valid = s.dropna()
    iqr_flag = pd.Series(False, index=s.index)
    z_flag = pd.Series(False, index=s.index)
    if len(valid) > 0:
        q1, q3 = valid.quantile(0.25), valid.quantile(0.75)
        iqr = q3 - q1
        iqr_flag = ((s < q1 - iqr_k * iqr) | (s > q3 + iqr_k * iqr)).fillna(False)
        std = valid.std(ddof=1) if len(valid) > 1 else 0.0
        if std and not math.isnan(std) and std > 0:
            z_flag = ((s - valid.mean()).abs() / std > z).fillna(False)
    return pd.DataFrame({"iqr": iqr_flag.astype(bool), "z": z_flag.astype(bool)}, index=s.index)


def _impute_series(s: pd.Series, max_gap: int) -> tuple[pd.Series, pd.Series, dict]:
    """Linearly interpolate interior NaN runs of at most `max_gap` days.

    Leading runs (before the first valid date) and trailing runs are never filled.
    Returns the filled series, a boolean mask of imputed days and gap details.
    """
    filled = s.copy()
    imputed = pd.Series(False, index=s.index)
    isna = s.isna().to_numpy()
    n = len(s)
    gaps: list[dict] = []
    leading = trailing = 0
    i = 0
    while i < n:
        if not isna[i]:
            i += 1
            continue
        j = i
        while j < n and isna[j]:
            j += 1
        length = j - i
        if i == 0:
            leading = length
        elif j == n:
            trailing = length
        else:
            fill = length <= max_gap
            if fill:
                lo, hi = s.iloc[i - 1], s.iloc[j]
                steps = np.arange(1, length + 1) / (length + 1)
                filled.iloc[i:j] = lo + (hi - lo) * steps
                imputed.iloc[i:j] = True
            gaps.append(
                {
                    "start": s.index[i].strftime("%Y-%m-%d"),
                    "end": s.index[j - 1].strftime("%Y-%m-%d"),
                    "days": int(length),
                    "imputed": bool(fill),
                }
            )
        i = j
    info = {"gaps": gaps, "leading_missing_days": int(leading), "trailing_missing_days": int(trailing)}
    return filled, imputed, info


def merge_demand(gen_daily: pd.DataFrame, neso_daily: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Combine demand from both sources on a common daily index.

    Dates covered by the generation source use its demand. Dates after the last
    valid generation demand date use NESO demand. MAPE is the mean of
    |gen - neso| / neso over days where both are valid (NESO is the reference).
    """
    index = gen_daily.index.union(neso_daily.index)
    merged = gen_daily.reindex(index)
    gen_mw = merged["demand_mw_mean"]
    neso_mw = neso_daily["demand_mw_mean"].reindex(index)

    both = gen_mw.notna() & neso_mw.notna() & (neso_mw != 0)
    ape = ((gen_mw - neso_mw).abs() / neso_mw.abs())[both]
    check: dict = {
        "overlap_days": int(both.sum()),
        "mape": float(ape.mean()) if len(ape) else None,
        "median_ape": float(ape.median()) if len(ape) else None,
        "reference": "neso",
    }

    gen_valid = gen_mw.dropna()
    gen_end = gen_valid.index.max() if len(gen_valid) else None
    ext_mask = neso_mw.notna() & (index > gen_end) if gen_end is not None else neso_mw.notna()
    if ext_mask.any():
        merged.loc[ext_mask, "demand_mw_mean"] = neso_mw[ext_mask]
        merged.loc[ext_mask, "demand_gwh"] = neso_daily["demand_gwh"].reindex(index)[ext_mask]
        check["neso_extension_range"] = {
            "start": index[ext_mask].min().strftime("%Y-%m-%d"),
            "end": index[ext_mask].max().strftime("%Y-%m-%d"),
            "days": int(ext_mask.sum()),
        }
    else:
        check["neso_extension_range"] = None
    check["generation_demand_last_valid_date"] = (
        gen_end.strftime("%Y-%m-%d") if gen_end is not None else None
    )
    merged.index.name = "date"
    return merged, check


def to_monthly(daily: pd.DataFrame) -> pd.DataFrame:
    """Monthly aggregates derived from the daily dataset (UTC calendar months).

    GWh is the sum of daily GWh and is NaN when any day of the month is missing.
    Mean MW is the mean of the daily mean MW values over the same complete months.
    `<name>_days_valid` counts the non NaN days.
    """
    out = pd.DataFrame()
    for name in SERIES:
        gwh = daily[f"{name}_gwh"]
        mw = daily[f"{name}_mw_mean"]
        grp_g = gwh.groupby(pd.Grouper(freq="MS"))
        grp_m = mw.groupby(pd.Grouper(freq="MS"))
        days_in_month = gwh.groupby(pd.Grouper(freq="MS")).size()
        valid = grp_g.count()
        complete = valid == days_in_month
        out[f"{name}_gwh"] = grp_g.sum(min_count=1).where(complete)
        out[f"{name}_mw_mean"] = grp_m.mean().where(complete)
        out[f"{name}_days_valid"] = valid.astype(int)
    out.index.name = "month"
    return out


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def _mask_leading_zeros(gen: pd.DataFrame, columns) -> tuple[pd.DataFrame, dict]:
    """Set samples before each column's first strictly positive sample to NaN."""
    gen = gen.copy()
    info: dict = {}
    for col in columns:
        positive = gen[col] > 0
        if not positive.any():
            raise ValueError(f"Column '{col}' has no strictly positive values")
        first_pos = positive.idxmax()
        before = gen.index < first_pos
        vals_before = gen.loc[before, col]
        info[col] = {
            "first_positive_timestamp": first_pos.strftime("%Y-%m-%d %H:%M:%S"),
            "samples_masked": int(before.sum()),
            "zeros_masked": int((vals_before == 0).sum()),
            "nonzero_before_first_positive": int((vals_before != 0).sum()),
        }
        gen.loc[before, col] = np.nan
    return gen, info


def _clean_float(x):
    if isinstance(x, (np.floating, float)):
        if math.isnan(x) or math.isinf(x):
            raise ValueError("NaN or infinity in audit")
        return float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    raise TypeError(f"Unsupported audit value {type(x)}")


def write_audit(audit: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(audit, sort_keys=True, indent=2, allow_nan=False, default=_clean_float)
    path.write_text(text + "\n", encoding="utf-8")


def _write_csv(df: pd.DataFrame, path: Path, precision: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out.index = out.index.strftime("%Y-%m-%d")
    out.to_csv(path, float_format=f"%.{precision}f", lineterminator="\n")


def run_ingest(cfg: Config = DEFAULT_CONFIG) -> IngestResult:
    gen_raw, neso_raw, facts = load_sources(cfg)
    audit: dict = {"sources": facts, "missing": {"raw": {}, "daily": {}}}
    audit["timestamp_handling"] = {
        "generation": "naive timestamps taken as UTC",
        "demand": "settlement date and period converted from Europe/London to UTC",
    }

    # Raw missing counts per column (before any processing).
    for key, df in (("generation", gen_raw), ("demand", neso_raw)):
        audit["missing"]["raw"][key] = {
            c: int(df[c].isna().sum()) for c in df.columns if c != TS_COL
        }

    # Deduplicate each source on its UTC timestamp.
    gen = gen_raw[[TS_COL, DEMAND_SOURCE_COL, *GEN_SERIES]].set_index(TS_COL)
    gen, dup_gen = drop_duplicates(gen, cfg.duplicate_rule)
    neso = neso_raw[[TS_COL, cfg.neso_demand_col]].set_index(TS_COL)
    neso, dup_neso = drop_duplicates(neso, cfg.duplicate_rule)
    audit["sources"]["generation"]["duplicates_removed"] = dup_gen
    audit["sources"]["demand"]["duplicates_removed"] = dup_neso
    audit["duplicate_rule"] = cfg.duplicate_rule

    gen_interval = infer_interval(gen.index)
    neso_interval = infer_interval(neso.index)
    audit["sources"]["generation"]["interval"] = f"{int(gen_interval.total_seconds() // 60)}min"
    audit["sources"]["demand"]["interval"] = f"{int(neso_interval.total_seconds() // 60)}min"

    # Pre-recording periods are literal zero in the generation file. Mask them.
    gen, zero_info = _mask_leading_zeros(gen, (*GEN_SERIES, DEMAND_SOURCE_COL))
    audit["leading_zero_masking"] = zero_info

    gen_daily = to_daily(gen, gen_interval, cfg.min_day_coverage)
    gen_daily = gen_daily.rename(
        columns={
            f"{DEMAND_SOURCE_COL}_mw_mean": "demand_mw_mean",
            f"{DEMAND_SOURCE_COL}_gwh": "demand_gwh",
        }
    )
    neso = neso.rename(columns={cfg.neso_demand_col: "demand"})
    neso_daily = to_daily(neso, neso_interval, cfg.min_day_coverage)

    daily, demand_check = merge_demand(gen_daily, neso_daily)
    audit["demand_check"] = demand_check

    # Continuous daily index.
    full_index = pd.date_range(daily.index.min(), daily.index.max(), freq="D", name="date")
    daily = daily.reindex(full_index)

    # Imputation of short interior gaps, per base series. Totals are derived afterwards.
    audit["imputed"] = {}
    audit["gap_handling"] = {
        "max_impute_gap_days": cfg.max_impute_gap_days,
        "min_day_coverage": cfg.min_day_coverage,
        "series": {},
    }
    base = (*GEN_SERIES, "demand")
    for name in base:
        mw_col, gwh_col = f"{name}_mw_mean", f"{name}_gwh"
        filled, mask, info = _impute_series(daily[mw_col], cfg.max_impute_gap_days)
        daily[mw_col] = filled
        daily.loc[mask, gwh_col] = filled[mask] * HOURS_PER_DAY / 1000.0
        audit["imputed"][name] = {
            "method": f"linear interpolation, interior gaps of at most {cfg.max_impute_gap_days} days",
            "count": int(mask.sum()),
        }
        audit["gap_handling"]["series"][name] = info

    # Total renewables: strict sum, NaN unless all four components are valid.
    daily["total_renewables_mw_mean"] = daily[[f"{n}_mw_mean" for n in RENEWABLE_PARTS]].sum(
        axis=1, min_count=len(RENEWABLE_PARTS)
    )
    daily["total_renewables_gwh"] = daily[[f"{n}_gwh" for n in RENEWABLE_PARTS]].sum(
        axis=1, min_count=len(RENEWABLE_PARTS)
    )
    audit["imputed"]["total_renewables"] = {
        "method": "derived from imputed components, not imputed separately",
        "count": 0,
    }
    audit["total_renewables_rule"] = "sum of wind, solar, hydro, biomass; NaN unless all four are valid"

    # Flags, first valid dates, missing counts.
    audit["outliers"] = {}
    audit["first_valid"] = {}
    for name in SERIES:
        mw_col = f"{name}_mw_mean"
        flags = flag_outliers(daily[mw_col], cfg.iqr_k, cfg.zscore_threshold)
        daily[f"{name}_iqr_flag"] = flags["iqr"]
        daily[f"{name}_z_flag"] = flags["z"]
        audit["outliers"][name] = {
            "iqr": int(flags["iqr"].sum()),
            "zscore": int(flags["z"].sum()),
        }
        s = daily[mw_col]
        fv = s.first_valid_index()
        audit["first_valid"][name] = fv.strftime("%Y-%m-%d") if fv is not None else None
        before = int(s.isna().loc[: fv - pd.Timedelta(days=1)].sum()) if fv is not None else int(len(s))
        audit["missing"]["daily"][name] = {
            "total": int(s.isna().sum()),
            "before_first_valid": before,
            "after_first_valid": int(s.isna().sum()) - before,
        }
    audit["outlier_thresholds"] = {
        "iqr_k": cfg.iqr_k,
        "zscore": cfg.zscore_threshold,
        "z_std_ddof": 1,
    }

    audit["daily"] = {
        "rows": int(len(daily)),
        "first_date": daily.index.min().strftime("%Y-%m-%d"),
        "last_date": daily.index.max().strftime("%Y-%m-%d"),
    }

    ordered = [
        f"{n}_{suffix}"
        for n in SERIES
        for suffix in ("mw_mean", "gwh", "iqr_flag", "z_flag")
    ]
    daily = daily[ordered]
    monthly = to_monthly(daily)
    audit["monthly"] = {"rows": int(len(monthly))}

    art = Path(cfg.artifacts_dir)
    _write_csv(daily, art / "csv" / "daily_dataset.csv", cfg.json_precision)
    _write_csv(monthly, art / "csv" / "monthly_dataset.csv", cfg.json_precision)
    write_audit(audit, art / "json" / "cleaning_audit.json")
    return IngestResult(daily=daily, monthly=monthly, audit=audit)


if __name__ == "__main__":
    run_ingest()
