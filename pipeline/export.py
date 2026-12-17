"""Deterministic export of JSON and CSV artefacts.

This module is the single writer for the six JSON artefacts, the CSV summary
tables and the copy of the JSON files in `web/public/data/`.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import sys
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.config import DEFAULT_CONFIG, Config

JSON_FILES = (
    "summary.json",
    "trends.json",
    "correlations.json",
    "forecasts.json",
    "metrics.json",
    "methodology.json",
)

ATTRIBUTION = [
    "Elexon (Balancing Mechanism Reporting Service open data)",
    "University of Sheffield (PV_Live solar estimates)",
    "NESO (National Energy System Operator historic demand data)",
]

LIBRARIES = ("pandas", "numpy", "statsmodels", "prophet", "lightgbm", "scikit-learn", "matplotlib", "seaborn")


def _clean(x, precision: int, where: str = "$"):
    """Convert to plain Python types, round floats, and reject NaN and infinity."""
    if isinstance(x, dict):
        return {str(k): _clean(v, precision, f"{where}.{k}") for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v, precision, f"{where}[{i}]") for i, v in enumerate(x)]
    if isinstance(x, np.ndarray):
        return _clean(x.tolist(), precision, where)
    if isinstance(x, (float, np.floating)):
        f = float(x)
        if math.isnan(f) or math.isinf(f):
            raise ValueError(f"NaN or infinity at {where}")
        return round(f, precision)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if x is None or isinstance(x, (str, int, bool)):
        return x
    raise TypeError(f"Unsupported value of type {type(x).__name__} at {where}")


def dump_json(obj, path, precision: int = DEFAULT_CONFIG.json_precision) -> None:
    """Write JSON with sorted keys, rounded floats and a trailing newline.

    Raises ValueError if any number is NaN or infinite.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_clean(obj, precision), sort_keys=True, indent=2, allow_nan=False, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def write_csv(df: pd.DataFrame, path, precision: int = DEFAULT_CONFIG.json_precision, index: bool = False) -> None:
    """Write a CSV with fixed float precision and LF line endings."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if df.select_dtypes(include=[np.number]).isin([np.inf, -np.inf]).to_numpy().any():
        raise ValueError("Infinity in CSV table")
    df.to_csv(path, index=index, float_format=f"%.{precision}f", lineterminator="\n")


def sync_web(json_dir, web_dir) -> None:
    """Copy the six JSON artefacts to the web data directory, replacing stale JSON files."""
    json_dir, web_dir = Path(json_dir), Path(web_dir)
    web_dir.mkdir(parents=True, exist_ok=True)
    for stale in web_dir.glob("*.json"):
        if stale.name not in JSON_FILES:
            stale.unlink()
    for name in JSON_FILES:
        src = json_dir / name
        if not src.is_file():
            raise FileNotFoundError(f"Missing artefact: {name}")
        shutil.copyfile(src, web_dir / name)


def _sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def library_versions() -> dict:
    out = {"python": ".".join(str(v) for v in sys.version_info[:3])}
    for lib in LIBRARIES:
        try:
            out[lib] = metadata.version(lib)
        except metadata.PackageNotFoundError:
            out[lib] = None
    return out


def build_methodology(cfg: Config, audit: dict, versions: dict) -> dict:
    """Build methodology.json content. Generic labels only, no raw file names or paths."""
    src = audit["sources"]
    art = Path(cfg.artifacts_dir) / "csv"
    return {
        "attribution": list(ATTRIBUTION),
        "cleaning": {
            "duplicate_rule": audit["duplicate_rule"],
            "duplicates_removed": {
                "generation": src["generation"]["duplicates_removed"],
                "demand": src["demand"]["duplicates_removed"],
            },
            "imputed_days": {k: v["count"] for k, v in audit["imputed"].items()},
            "max_impute_gap_days": cfg.max_impute_gap_days,
            "min_day_coverage": cfg.min_day_coverage,
            "outlier_flags": audit["outliers"],
            "outlier_thresholds": {"iqr_k": cfg.iqr_k, "zscore": cfg.zscore_threshold},
            "first_valid": audit["first_valid"],
        },
        "datasets": {
            "generation": {
                "label": "Great Britain generation by fuel type",
                "interval": src["generation"]["interval"],
                "rows": src["generation"]["rows"],
                "sha256": _sha256(cfg.gen_csv),
            },
            "demand": {
                "label": "Great Britain national demand",
                "interval": src["demand"]["interval"],
                "rows": src["demand"]["rows"],
                "sha256": _sha256(cfg.neso_csv),
            },
            "daily": {
                "label": "Daily dataset",
                "rows": audit["daily"]["rows"],
                "first_date": audit["daily"]["first_date"],
                "last_date": audit["daily"]["last_date"],
                "sha256": _sha256(art / "daily_dataset.csv"),
            },
            "monthly": {
                "label": "Monthly dataset",
                "rows": audit["monthly"]["rows"],
                "sha256": _sha256(art / "monthly_dataset.csv"),
            },
        },
        "evaluation": {
            "horizon_days": cfg.horizon_days,
            "interval_alpha": cfg.interval_alpha,
            "metrics": ["rmse", "mae"],
            "origin_step_days": cfg.origin_step_days,
            "seasonal_period": cfg.seasonal_period,
            "unit": "GWh/day",
        },
        "libraries": versions,
        "models": {
            "names": list(cfg.models),
            "targets": list(cfg.targets),
            "arima_orders": [list(o) for o in cfg.arima_orders],
            "sarima_orders": [list(o) for o in cfg.sarima_orders],
            "sarima_seasonal_orders": [list(o) for o in cfg.sarima_seasonal_orders],
            "lags": list(cfg.lags),
            "lightgbm": dict(cfg.lightgbm_params),
        },
        "precision": cfg.json_precision,
        "seed": cfg.seed,
        "splits": {
            "train_end": cfg.train_end.isoformat(),
            "val_end": cfg.val_end.isoformat(),
            "test_end": cfg.test_end.isoformat(),
        },
    }


def _summary_tables(artifacts: dict, cfg: Config) -> dict:
    """Build the CSV summary tables from the JSON artefact content."""
    tables: dict = {}
    rows = []
    overall = artifacts["metrics"]["overall"]
    coverage = artifacts["metrics"]["coverage"]
    for target in sorted(overall):
        for model in sorted(overall[target]):
            m = overall[target][model]
            if m.get("status") != "ok":
                continue
            rows.append({
                "target": target, "model": model, "rmse": m["rmse"], "mae": m["mae"], "n": m["n"],
                "coverage": coverage[target][model],
            })
    tables["metrics_overall"] = pd.DataFrame(rows, columns=["target", "model", "rmse", "mae", "n", "coverage"])
    rows = []
    for target, models in sorted(artifacts["metrics"]["by_season"].items()):
        for model, seasons in sorted(models.items()):
            for season, m in sorted(seasons.items()):
                rows.append({"target": target, "model": model, "season": season,
                             "rmse": m["rmse"], "mae": m["mae"], "n": m["n"]})
    tables["metrics_by_season"] = pd.DataFrame(rows, columns=["target", "model", "season", "rmse", "mae", "n"])
    rows = [{"series": s, "year": int(y), "gwh": v}
            for s, yrs in sorted(artifacts["trends"]["annual_gwh"].items()) for y, v in sorted(yrs.items())]
    tables["annual_gwh"] = pd.DataFrame(rows, columns=["series", "year", "gwh"])
    corr = artifacts["correlations"]
    rows = [{"series": s, "pearson_vs_demand": r, "n_obs": corr["n_obs"][s]}
            for s, r in sorted(corr["pearson_vs_demand"].items())]
    tables["correlations"] = pd.DataFrame(rows, columns=["series", "pearson_vs_demand", "n_obs"])
    return tables


def run_export(cfg: Config = DEFAULT_CONFIG, analysis: dict | None = None, benchmark=None) -> dict:
    """Write all JSON and CSV summary artefacts and sync them to the web directory.

    `analysis` is the dict from `eda.run_analysis` and `benchmark` is a
    `forecast.BenchmarkResult`. When omitted, the analysis is recomputed from the
    daily and monthly CSVs and the forecast and metrics are read from the existing
    JSON artefacts.
    """
    from pipeline import eda  # local import avoids a cycle, eda uses dump_json

    art = Path(cfg.artifacts_dir)
    json_dir, csv_dir = art / "json", art / "csv"
    p = cfg.json_precision
    if analysis is None:
        daily, monthly = eda.load_datasets(cfg)
        analysis = eda.run_analysis(daily, monthly, cfg)
    if benchmark is not None:
        forecasts, metrics = benchmark.forecasts, benchmark.metrics
    else:
        forecasts = json.loads((json_dir / "forecasts.json").read_text(encoding="utf-8"))
        metrics = json.loads((json_dir / "metrics.json").read_text(encoding="utf-8"))
    audit = json.loads((json_dir / "cleaning_audit.json").read_text(encoding="utf-8"))

    artifacts = {
        "summary": analysis["summary"],
        "trends": analysis["trends"],
        "correlations": analysis["correlations"],
        "forecasts": forecasts,
        "metrics": metrics,
        "methodology": build_methodology(cfg, audit, library_versions()),
    }
    for key, obj in artifacts.items():
        dump_json(obj, json_dir / f"{key}.json", p)
    for name, table in _summary_tables(artifacts, cfg).items():
        write_csv(table, csv_dir / f"summary_{name}.csv", p)
    sync_web(json_dir, cfg.web_data_dir)
    return artifacts


if __name__ == "__main__":
    run_export()
