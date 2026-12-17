"""Exploratory analysis of the cleaned daily and monthly datasets.

Produces the content of `trends.json`, `correlations.json` and `summary.json`.
Every number is computed from the datasets. Dates before a series first valid
date are missing and are never treated as zero.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.config import DEFAULT_CONFIG, Config

GEN_SOURCES = ("wind", "solar", "hydro", "biomass", "total_renewables")
ALL_SERIES = GEN_SOURCES + ("demand",)
WINTER_MONTHS = (12, 1, 2)
SUMMER_MONTHS = (6, 7, 8)
MIN_MONTHS_FOR_ANOMALY = 3


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _gwh(daily: pd.DataFrame, name: str) -> pd.Series:
    return daily[f"{name}_gwh"]


def _year_status(daily: pd.DataFrame, name: str, year: int) -> str | None:
    """None when the year is complete for the source, else the reason it is excluded."""
    s = _gwh(daily, name)
    first_valid = s.first_valid_index()
    if first_valid is None:
        return "no_valid_data"
    start, end = pd.Timestamp(year=year, month=1, day=1), pd.Timestamp(year=year, month=12, day=31)
    if start < first_valid:
        return "starts_before_first_valid_date"
    days = pd.date_range(start, end, freq="D")
    present = s.reindex(days)
    if present.isna().any():
        return "missing_days"
    return None


def _round(x, precision: int):
    """Recursively replace NaN with None and round floats."""
    if isinstance(x, dict):
        return {str(k): _round(v, precision) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v, precision) for v in x]
    if isinstance(x, (np.floating, float)):
        f = float(x)
        return None if math.isnan(f) or math.isinf(f) else round(f, precision)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def _pct(a: float, b: float) -> float:
    return (a - b) / b * 100.0


# ---------------------------------------------------------------------------
# Requirement 5.1, 5.6
# ---------------------------------------------------------------------------

def annual_totals(daily: pd.DataFrame) -> dict:
    """Annual GWh per source for complete years, plus excluded years with reasons.

    A year is complete for a source when it starts on or after the source first
    valid date and every day of the calendar year is present after imputation.
    Returns {"annual_gwh": {source: {year: gwh}}, "excluded_years": {source: [{year, reason}]}}.
    """
    years = range(int(daily.index.min().year), int(daily.index.max().year) + 1)
    annual: dict = {}
    excluded: dict = {}
    for name in ALL_SERIES:
        s = _gwh(daily, name)
        annual[name] = {}
        excluded[name] = []
        for year in years:
            reason = _year_status(daily, name, year)
            if reason is None:
                annual[name][str(year)] = float(s[s.index.year == year].sum())
            else:
                excluded[name].append({"year": int(year), "reason": reason})
    return {"annual_gwh": annual, "excluded_years": excluded}


# ---------------------------------------------------------------------------
# Requirement 5.2
# ---------------------------------------------------------------------------

def renewable_share(daily: pd.DataFrame, monthly: pd.DataFrame, annual: dict | None = None) -> dict:
    """Renewable share (total renewables GWh / demand GWh, as a fraction).

    Monthly values use complete months only. Annual values use years that are
    complete for both total renewables and demand.
    """
    if annual is None:
        annual = annual_totals(daily)["annual_gwh"]
    ren = monthly["total_renewables_gwh"]
    dem = monthly["demand_gwh"]
    share = (ren / dem).where(ren.notna() & dem.notna() & (dem > 0))
    share = share.dropna()
    annual_share = {}
    for year, ren_gwh in annual["total_renewables"].items():
        dem_gwh = annual["demand"].get(year)
        if dem_gwh:
            annual_share[year] = ren_gwh / dem_gwh
    return {
        "definition": "total renewables GWh divided by demand GWh, as a fraction",
        "monthly": {
            "month": [d.strftime("%Y-%m") for d in share.index],
            "share": [float(v) for v in share.to_numpy()],
        },
        "annual": annual_share,
    }


# ---------------------------------------------------------------------------
# Requirement 5.3
# ---------------------------------------------------------------------------

def seasonal_stats(daily: pd.DataFrame) -> dict:
    """Mean and sample standard deviation of daily GWh in winter (DJF) and summer (JJA)."""
    out: dict = {}
    months = daily.index.month
    for name in ALL_SERIES:
        s = _gwh(daily, name)
        out[name] = {}
        for label, season_months in (("winter", WINTER_MONTHS), ("summer", SUMMER_MONTHS)):
            vals = s[np.isin(months, season_months)].dropna()
            out[name][label] = {
                "mean_gwh": float(vals.mean()) if len(vals) else None,
                "std_gwh": float(vals.std(ddof=1)) if len(vals) > 1 else None,
                "n_days": int(len(vals)),
            }
    return out


# ---------------------------------------------------------------------------
# Requirement 5.4
# ---------------------------------------------------------------------------

def anomalies(monthly: pd.DataFrame, z: float) -> list[dict]:
    """Months whose GWh deviates from the same calendar month in other years.

    The z-score of a month is (value - mean) / std (ddof=1) over all complete
    months with the same calendar month for that source. A month is anomalous
    when |z| exceeds the Config threshold. Calendar months with fewer than
    three valid values are skipped.
    """
    rows: list[dict] = []
    for name in GEN_SOURCES:
        s = monthly[f"{name}_gwh"].dropna()
        for cal_month in range(1, 13):
            group = s[s.index.month == cal_month]
            if len(group) < MIN_MONTHS_FOR_ANOMALY:
                continue
            mean, std = group.mean(), group.std(ddof=1)
            if not std or math.isnan(std) or std <= 0:
                continue
            for ts, value in group.items():
                score = (value - mean) / std
                if abs(score) > z:
                    rows.append(
                        {
                            "source": name,
                            "month": ts.strftime("%Y-%m"),
                            "gwh": float(value),
                            "calendar_month_mean_gwh": float(mean),
                            "z": float(score),
                            "direction": "high" if score > 0 else "low",
                        }
                    )
    rows.sort(key=lambda r: (r["source"], r["month"]))
    return rows


# ---------------------------------------------------------------------------
# Requirement 5.5
# ---------------------------------------------------------------------------

def correlations(daily: pd.DataFrame) -> dict:
    """Pearson correlation of daily GWh of each source with demand, on days both are valid."""
    demand = _gwh(daily, "demand")
    pearson: dict = {}
    n_obs: dict = {}
    for name in GEN_SOURCES:
        pair = pd.concat([_gwh(daily, name), demand], axis=1, keys=["x", "y"]).dropna()
        n_obs[name] = int(len(pair))
        if len(pair) > 2 and pair["x"].std() > 0 and pair["y"].std() > 0:
            pearson[name] = float(pair["x"].corr(pair["y"], method="pearson"))
        else:
            pearson[name] = None
    return {"pearson_vs_demand": pearson, "n_obs": n_obs}


# ---------------------------------------------------------------------------
# Requirement 5.7
# ---------------------------------------------------------------------------

def wind_2021_check(annual: dict) -> dict:
    """Compare 2021 annual wind GWh with 2020 and 2022.

    `annual` is the `annual_gwh` mapping. A dip means 2021 is below both
    neighbouring years. Returns status "insufficient data" if any of the three
    years is not a complete wind year.
    """
    wind = annual.get("wind", {})
    if not all(y in wind for y in ("2020", "2021", "2022")):
        return {"status": "insufficient data", "dip": None}
    g20, g21, g22 = wind["2020"], wind["2021"], wind["2022"]
    mean_adj = (g20 + g22) / 2.0
    return {
        "status": "ok",
        "dip": bool(g21 < g20 and g21 < g22),
        "gwh_2020": g20,
        "gwh_2021": g21,
        "gwh_2022": g22,
        "pct_vs_2020": _pct(g21, g20),
        "pct_vs_2022": _pct(g21, g22),
        "pct_vs_adjacent_mean": _pct(g21, mean_adj),
    }


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def _monthly_block(monthly: pd.DataFrame) -> dict:
    return {
        "month": [d.strftime("%Y-%m") for d in monthly.index],
        "gwh": {n: [float(v) for v in monthly[f"{n}_gwh"].to_numpy()] for n in ALL_SERIES},
        "mw_mean": {n: [float(v) for v in monthly[f"{n}_mw_mean"].to_numpy()] for n in ALL_SERIES},
    }


def _headline_findings(daily, annual, excluded, share, seasonal, anomaly_rows, wind21, corr) -> list[dict]:
    findings: list[dict] = []
    ann_share = share["annual"]
    if ann_share:
        years = sorted(ann_share)
        first, last = years[0], years[-1]
        findings.append(
            {
                "id": "renewable_share_trend",
                "text": (
                    f"Renewable share of demand rose from {ann_share[first] * 100:.1f}% in {first} "
                    f"to {ann_share[last] * 100:.1f}% in {last} (complete years only)."
                ),
            }
        )
    wind = annual["wind"]
    if len(wind) >= 2:
        years = sorted(wind)
        findings.append(
            {
                "id": "wind_growth",
                "text": (
                    f"Annual wind generation was {wind[years[0]]:.0f} GWh in {years[0]} "
                    f"and {wind[years[-1]]:.0f} GWh in {years[-1]}."
                ),
            }
        )
    if wind21["status"] == "ok":
        word = "fell below" if wind21["dip"] else "did not fall below"
        findings.append(
            {
                "id": "wind_2021",
                "text": (
                    f"Wind generation in 2021 {word} both neighbouring years: "
                    f"{wind21['pct_vs_2020']:+.1f}% versus 2020 and {wind21['pct_vs_2022']:+.1f}% versus 2022."
                ),
            }
        )
    else:
        findings.append({"id": "wind_2021", "text": "Insufficient data to assess a 2021 wind dip."})
    w, s = seasonal["wind"]["winter"]["mean_gwh"], seasonal["wind"]["summer"]["mean_gwh"]
    if w is not None and s is not None:
        findings.append(
            {
                "id": "wind_seasonality",
                "text": f"Mean daily wind generation is {w:.1f} GWh in winter and {s:.1f} GWh in summer.",
            }
        )
    w, s = seasonal["solar"]["winter"]["mean_gwh"], seasonal["solar"]["summer"]["mean_gwh"]
    if w is not None and s is not None:
        findings.append(
            {
                "id": "solar_seasonality",
                "text": f"Mean daily solar generation is {w:.1f} GWh in winter and {s:.1f} GWh in summer.",
            }
        )
    valid = {k: v for k, v in corr["pearson_vs_demand"].items() if v is not None}
    if valid:
        top = max(valid, key=lambda k: abs(valid[k]))
        findings.append(
            {
                "id": "demand_correlation",
                "text": (
                    f"The strongest daily correlation with demand is {top.replace('_', ' ')} "
                    f"(r = {valid[top]:.2f}, n = {corr['n_obs'][top]})."
                ),
            }
        )
    findings.append(
        {
            "id": "anomalies",
            "text": f"{len(anomaly_rows)} source months deviate from their calendar month norm by more than the configured z-score.",
        }
    )
    return findings


def run_analysis(daily: pd.DataFrame, monthly: pd.DataFrame, cfg: Config = DEFAULT_CONFIG) -> dict:
    """Compute trends, correlations and summary content. Returns a dict of three artefacts."""
    totals = annual_totals(daily)
    annual, excluded = totals["annual_gwh"], totals["excluded_years"]
    share = renewable_share(daily, monthly, annual)
    seasonal = seasonal_stats(daily)
    anomaly_rows = anomalies(monthly, cfg.anomaly_zscore)
    corr = correlations(daily)
    wind21 = wind_2021_check(annual)

    trends = {
        "annual_gwh": annual,
        "excluded_years": excluded,
        "renewable_share": share,
        "seasonal": seasonal,
        "anomalies": anomaly_rows,
        "wind_2021": wind21,
        "monthly": _monthly_block(monthly),
    }

    series_info: dict = {}
    for name in ALL_SERIES:
        s = _gwh(daily, name)
        fv, lv = s.first_valid_index(), s.last_valid_index()
        series_info[name] = {
            "first_valid": fv.strftime("%Y-%m-%d") if fv is not None else None,
            "last_valid": lv.strftime("%Y-%m-%d") if lv is not None else None,
            "n_valid_days": int(s.notna().sum()),
            "complete_years": [int(y) for y in sorted(annual[name])],
        }
    summary = {
        "date_range": {
            "start": daily.index.min().strftime("%Y-%m-%d"),
            "end": daily.index.max().strftime("%Y-%m-%d"),
            "n_days": int(len(daily)),
        },
        "series": series_info,
        "headline_findings": _headline_findings(
            daily, annual, excluded, share, seasonal, anomaly_rows, wind21, corr
        ),
    }
    p = cfg.json_precision
    return {
        "trends": _round(trends, p),
        "correlations": _round(corr, p),
        "summary": _round(summary, p),
    }


def load_datasets(cfg: Config = DEFAULT_CONFIG) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the daily and monthly CSV artefacts written by ingestion."""
    csv_dir = Path(cfg.artifacts_dir) / "csv"
    daily = pd.read_csv(csv_dir / "daily_dataset.csv", index_col="date", parse_dates=["date"])
    monthly = pd.read_csv(csv_dir / "monthly_dataset.csv", index_col="month", parse_dates=["month"])
    return daily, monthly


def write_json(obj: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run_eda(cfg: Config = DEFAULT_CONFIG) -> dict:
    daily, monthly = load_datasets(cfg)
    result = run_analysis(daily, monthly, cfg)
    json_dir = Path(cfg.artifacts_dir) / "json"
    for key, obj in result.items():
        write_json(obj, json_dir / f"{key}.json")
    return result


if __name__ == "__main__":
    run_eda()
