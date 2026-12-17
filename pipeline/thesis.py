"""Render docs/verified-results.md from the JSON artefacts and the pipeline source.

Every number in the output comes from an artefact, passed through the template in
pipeline/templates/verified-results.md.j2. Nothing is typed in by hand.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from pipeline.config import DEFAULT_CONFIG, ROOT, Config

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
TEMPLATE_NAME = "verified-results.md.j2"
OUTPUT_NAME = "verified-results.md"

DASH_RE = re.compile("[\u2013\u2014]")

MODEL_LABELS = {
    "seasonal_naive": "Seasonal naive",
    "arima": "ARIMA",
    "sarima": "SARIMA",
    "prophet": "Prophet",
    "lightgbm": "LightGBM",
}
TARGET_LABELS = {
    "total_renewables": "Total renewables",
    "wind": "Wind",
    "solar": "Solar",
    "hydro": "Hydro",
    "biomass": "Biomass",
}
SERIES_LABELS = {**TARGET_LABELS, "demand": "Demand"}

# Chart file names are fixed in pipeline/charts.py. Captions carry no numbers.
CHARTS = [
    ("annual_generation.png", "Annual generation by source in GWh, complete years only."),
    ("renewable_share.png", "Renewable share of demand by year."),
    ("seasonal_boxplots.png", "Daily generation by source, winter versus summer."),
    ("correlation_heatmap.png", "Correlation between daily generation sources and demand."),
    ("forecast_scorecard.png", "RMSE and MAE for every model and series on the test split."),
] + [
    (f"forecast_{t}_{kind}.png", cap.format(label=TARGET_LABELS[t].lower()))
    for t in ("total_renewables", "wind", "solar", "hydro", "biomass")
    for kind, cap in (
        ("actual_vs_pred", "Actual versus predicted daily {label} generation for each model on the test split."),
        ("residuals", "Residual histograms of daily {label} generation for each model on the test split."),
    )
]

# Functions copied verbatim from pipeline source into the code snippets section.
SNIPPETS = [
    ("Duplicate removal", "ingest.py", "drop_duplicates"),
    ("Outlier flagging", "ingest.py", "flag_outliers"),
    ("Gap imputation", "ingest.py", "_impute_series"),
    ("Seasonal naive forecast", "forecast.py", "_seasonal_naive"),
    ("Rolling origins", "forecast.py", "rolling_origins"),
    ("Error metrics", "forecast.py", "metrics"),
]


def fmt_metric(value, precision: int = DEFAULT_CONFIG.json_precision) -> str:
    """Format one Metric_Cell at the artefact precision."""
    return f"{value:.{precision}f}"


def fmt_pct(fraction: float, places: int = 2) -> str:
    """Fraction to a percentage string, e.g. 0.2185 -> '21.85%'."""
    return f"{fraction * 100:.{places}f}%"


def fmt_int(n) -> str:
    return str(int(n))


def extract_function(path: Path, name: str) -> str:
    """Return the exact source text of a top level function."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for node in ast.parse(text).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            start = (node.decorator_list[0].lineno if node.decorator_list else node.lineno) - 1
            return "\n".join(lines[start:node.end_lineno])
    raise KeyError(f"function {name} not found in {path}")


def _cell(entry: dict, key: str, precision: int) -> str:
    if entry.get("status") != "ok" or key not in entry:
        return str(entry.get("status", "missing"))
    return fmt_metric(entry[key], precision)


def metric_table(metrics: dict, key: str, models: list[str], targets: list[str], precision: int) -> list[list[str]]:
    """Rows of formatted cells: label, then one cell per model."""
    rows = []
    for t in targets:
        row = [TARGET_LABELS.get(t, t)]
        for m in models:
            row.append(_cell(metrics["overall"][t][m], key, precision))
        rows.append(row)
    return rows


def best_models(metrics: dict, models: list[str], targets: list[str], precision: int) -> list[dict]:
    """Lowest RMSE model per target, with its MAE, and the seasonal naive RMSE as baseline."""
    out = []
    for t in targets:
        ok = {m: metrics["overall"][t][m] for m in models
              if metrics["overall"][t][m].get("status") == "ok"}
        best = min(ok, key=lambda m: ok[m]["rmse"])
        entry = {
            "target": TARGET_LABELS.get(t, t),
            "model": MODEL_LABELS.get(best, best),
            "rmse": fmt_metric(ok[best]["rmse"], precision),
            "mae": fmt_metric(ok[best]["mae"], precision),
        }
        if "seasonal_naive" in ok:
            entry["naive_rmse"] = fmt_metric(ok["seasonal_naive"]["rmse"], precision)
        out.append(entry)
    return out


def load_artifacts(json_dir: Path) -> dict:
    names = ("cleaning_audit", "metrics", "methodology", "summary", "trends", "correlations")
    return {n: json.loads((json_dir / f"{n}.json").read_text(encoding="utf-8")) for n in names}


def build_context(art: dict, pipeline_dir: Path, charts_dir: Path, chart_prefix: str = "artifacts/charts") -> dict:
    metrics, audit, meth = art["metrics"], art["cleaning_audit"], art["methodology"]
    trends, summ, corr = art["trends"], art["summary"], art["correlations"]
    precision = int(meth["precision"])
    models = list(meth["models"]["names"])
    targets = list(meth["models"]["targets"])
    series = [s for s in SERIES_LABELS if s in audit["first_valid"]]

    charts = []
    for fname, caption in CHARTS:
        if not (charts_dir / fname).is_file():
            raise FileNotFoundError(f"chart {fname} not found in {charts_dir}; run the charts step first")
        charts.append({"file": f"{chart_prefix}/{fname}", "caption": caption})

    snippets = [
        {"title": title, "file": f"pipeline/{fname}", "code": extract_function(pipeline_dir / fname, func)}
        for title, fname, func in SNIPPETS
    ]

    annual = trends["annual_gwh"]
    share = trends["renewable_share"]["annual"]
    share_years = sorted(share, key=int)
    w21 = trends["wind_2021"]
    seasonal = trends["seasonal"]
    dc = audit["demand_check"]
    out_flags = audit["outliers"]

    corr_rows = [
        {"label": SERIES_LABELS.get(k, k), "r": fmt_metric(v, precision), "n": fmt_int(corr["n_obs"][k])}
        for k, v in corr["pearson_vs_demand"].items()
    ]
    strongest = max(corr["pearson_vs_demand"], key=lambda k: abs(corr["pearson_vs_demand"][k]))

    return {
        "models": [MODEL_LABELS.get(m, m) for m in models],
        "rmse_rows": metric_table(metrics, "rmse", models, targets, precision),
        "mae_rows": metric_table(metrics, "mae", models, targets, precision),
        "best": best_models(metrics, models, targets, precision),
        "n_origin_days": fmt_int(metrics["overall"][targets[0]][models[0]]["n"]),
        "unit": meth["evaluation"]["unit"],
        "horizon": meth["evaluation"]["horizon_days"],
        "origin_step": meth["evaluation"]["origin_step_days"],
        "season_period": meth["evaluation"]["seasonal_period"],
        "alpha_cover": fmt_pct(1 - meth["evaluation"]["interval_alpha"], 0),
        "splits": meth["splits"],
        "seed": meth["seed"],
        "failures": len(metrics["failures"]),
        "cleaning": {
            "first_date": audit["daily"]["first_date"],
            "last_date": audit["daily"]["last_date"],
            "rows": fmt_int(audit["daily"]["rows"]),
            "duplicate_rule": audit["duplicate_rule"],
            "dups_generation": fmt_int(meth["cleaning"]["duplicates_removed"]["generation"]),
            "dups_demand": fmt_int(meth["cleaning"]["duplicates_removed"]["demand"]),
            "max_gap": audit["gap_handling"]["max_impute_gap_days"],
            "min_cov": fmt_pct(audit["gap_handling"]["min_day_coverage"], 0),
            "iqr_k": audit["outlier_thresholds"]["iqr_k"],
            "z": audit["outlier_thresholds"]["zscore"],
            "rows_by_series": [
                {
                    "label": SERIES_LABELS.get(s, s),
                    "first_valid": audit["first_valid"][s],
                    "imputed": fmt_int(audit["imputed"][s]["count"]),
                    "iqr": fmt_int(out_flags[s]["iqr"]),
                    "zscore": fmt_int(out_flags[s]["zscore"]),
                }
                for s in series
            ],
            "demand_check": {
                "overlap_days": fmt_int(dc["overlap_days"]),
                "mape": fmt_pct(dc["mape"]),
                "median_ape": fmt_pct(dc["median_ape"]),
                "last_gen_date": dc["generation_demand_last_valid_date"],
            },
        },
        "trends": {
            "share_first_year": share_years[0],
            "share_first": fmt_pct(share[share_years[0]]),
            "share_last_year": share_years[-1],
            "share_last": fmt_pct(share[share_years[-1]]),
            "wind_first_year": min(annual["wind"], key=int),
            "wind_first": fmt_int(round(annual["wind"][min(annual["wind"], key=int)])),
            "wind_last_year": max(annual["wind"], key=int),
            "wind_last": fmt_int(round(annual["wind"][max(annual["wind"], key=int)])),
            "wind_winter": f"{seasonal['wind']['winter']['mean_gwh']:.1f}",
            "wind_summer": f"{seasonal['wind']['summer']['mean_gwh']:.1f}",
            "solar_winter": f"{seasonal['solar']['winter']['mean_gwh']:.1f}",
            "solar_summer": f"{seasonal['solar']['summer']['mean_gwh']:.1f}",
            "w21": {
                "dip": bool(w21["dip"]) and w21.get("status") == "ok",
                "vs_2020": f"{abs(w21['pct_vs_2020']):.1f}",
                "vs_2022": f"{abs(w21['pct_vs_2022']):.1f}",
            },
            "anomaly_count": len(trends["anomalies"]),
        },
        "corr_rows": corr_rows,
        "strongest": SERIES_LABELS.get(strongest, strongest).lower(),
        "strongest_r": fmt_metric(corr["pearson_vs_demand"][strongest], precision),
        "strongest_n": fmt_int(corr["n_obs"][strongest]),
        "charts": charts,
        "snippets": snippets,
        "headline": [h["text"] for h in summ["headline_findings"]],
    }


def render(context: dict, template_dir: Path = TEMPLATE_DIR) -> str:
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    text = env.get_template(TEMPLATE_NAME).render(**context)
    bad = DASH_RE.search(text)
    if bad:
        line = text[: bad.start()].count("\n") + 1
        raise ValueError(f"Dash_Character found in thesis pack at line {line}")
    return text


def run_thesis(cfg: Config = DEFAULT_CONFIG) -> Path:
    art_dir = cfg.artifacts_dir
    art = load_artifacts(art_dir / "json")
    ctx = build_context(art, ROOT / "pipeline", art_dir / "charts")
    text = render(ctx)
    out = ROOT / "docs" / OUTPUT_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


if __name__ == "__main__":
    print(run_thesis())
