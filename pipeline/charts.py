"""Static figures for the thesis, saved as 300 DPI PNG files in artifacts/charts/.

EDA figures are drawn from the EDA artefacts (`trends.json`) and the daily
dataset. Figure style, size and file names are fixed so output is stable.
Forecast figures (actual versus predicted, residual histograms, scorecard)
are drawn from `forecasts.json` and `metrics.json`.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend, must precede pyplot import

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

from pipeline.config import DEFAULT_CONFIG, Config  # noqa: E402

DPI = 300
SOURCES = ("wind", "solar", "hydro", "biomass")
CORR_SERIES = ("wind", "solar", "hydro", "biomass", "total_renewables", "demand")
LABELS = {
    "wind": "Wind",
    "solar": "Solar",
    "hydro": "Hydro",
    "biomass": "Biomass",
    "total_renewables": "Total renewables",
    "demand": "Demand",
}
COLOURS = {
    "wind": "#1f77b4",
    "solar": "#ff7f0e",
    "hydro": "#2ca02c",
    "biomass": "#8c564b",
    "total_renewables": "#222222",
    "demand": "#7f7f7f",
}
WINTER_MONTHS = (12, 1, 2)
SUMMER_MONTHS = (6, 7, 8)

FILE_ANNUAL = "annual_generation.png"
FILE_SHARE = "renewable_share.png"
FILE_SEASONAL = "seasonal_boxplots.png"
FILE_HEATMAP = "correlation_heatmap.png"
FILE_SCORECARD = "forecast_scorecard.png"

FORECAST_SERIES = ("wind", "solar", "hydro", "biomass", "total_renewables")
MODELS = ("seasonal_naive", "arima", "sarima", "prophet", "lightgbm")
MODEL_LABELS = {
    "seasonal_naive": "Seasonal naive",
    "arima": "ARIMA",
    "sarima": "SARIMA",
    "prophet": "Prophet",
    "lightgbm": "LightGBM",
}
MODEL_COLOURS = {
    "seasonal_naive": "#7f7f7f",
    "arima": "#1f77b4",
    "sarima": "#2ca02c",
    "prophet": "#ff7f0e",
    "lightgbm": "#d62728",
}


# ---------------------------------------------------------------------------
# Shared helpers (also used by forecast figures)
# ---------------------------------------------------------------------------

def apply_style() -> None:
    """Fixed style so repeated runs give identical images."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.dpi": 100,
            "savefig.dpi": DPI,
            "font.family": "DejaVu Sans",
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "svg.hashsalt": "caelum",
        }
    )


def save_figure(fig: plt.Figure, path: Path) -> Path:
    """Save at 300 DPI without version or date metadata, then close the figure."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    return path


def charts_dir(cfg: Config) -> Path:
    return Path(cfg.artifacts_dir) / "charts"


# ---------------------------------------------------------------------------
# EDA figures
# ---------------------------------------------------------------------------

def plot_annual_generation(trends: dict, path: Path) -> Path:
    """Stacked bars of annual GWh per source, for years complete for every source."""
    annual = trends["annual_gwh"]
    years = sorted(set.intersection(*(set(annual[n]) for n in SOURCES)))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bottom = np.zeros(len(years))
    for name in SOURCES:
        vals = np.array([annual[name][y] for y in years], dtype=float) / 1000.0
        ax.bar(years, vals, bottom=bottom, label=LABELS[name], color=COLOURS[name])
        bottom += vals
    ax.set_title("Annual renewable generation by source (complete years)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Generation (TWh)")
    ax.legend(loc="upper left", frameon=True)
    return save_figure(fig, path)


def plot_renewable_share(trends: dict, path: Path) -> Path:
    """Monthly renewable share of demand with the annual share overlaid."""
    share = trends["renewable_share"]
    months = pd.to_datetime([m + "-01" for m in share["monthly"]["month"]])
    monthly = np.array(share["monthly"]["share"], dtype=float) * 100.0
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(months, monthly, color=COLOURS["wind"], linewidth=1.2, label="Monthly share")
    ann_years = sorted(share["annual"])
    ax.step(
        [pd.Timestamp(f"{y}-07-01") for y in ann_years],
        [share["annual"][y] * 100.0 for y in ann_years],
        where="mid",
        color=COLOURS["total_renewables"],
        linewidth=2.0,
        marker="o",
        label="Annual share (complete years)",
    )
    ax.set_title("Renewable share of demand")
    ax.set_xlabel("Date")
    ax.set_ylabel("Share of demand (%)")
    ax.legend(loc="upper left", frameon=True)
    return save_figure(fig, path)


def plot_seasonal_boxplots(daily: pd.DataFrame, path: Path) -> Path:
    """Winter (DJF) versus summer (JJA) boxplots of daily GWh for each source."""
    rows = []
    months = daily.index.month
    for label, season_months in (("Winter", WINTER_MONTHS), ("Summer", SUMMER_MONTHS)):
        mask = np.isin(months, season_months)
        for name in SOURCES:
            vals = daily.loc[mask, f"{name}_gwh"].dropna()
            rows.append(pd.DataFrame({"Source": LABELS[name], "Season": label, "GWh": vals.to_numpy()}))
    data = pd.concat(rows, ignore_index=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.boxplot(
        data=data,
        x="Source",
        y="GWh",
        hue="Season",
        order=[LABELS[n] for n in SOURCES],
        hue_order=["Winter", "Summer"],
        palette={"Winter": "#4c72b0", "Summer": "#dd8452"},
        fliersize=2,
        ax=ax,
    )
    ax.set_title("Daily generation by season")
    ax.set_xlabel("Source")
    ax.set_ylabel("Daily generation (GWh)")
    return save_figure(fig, path)


def plot_correlation_heatmap(daily: pd.DataFrame, path: Path) -> Path:
    """Pearson correlation of daily GWh between sources and demand (pairwise valid days)."""
    cols = {LABELS[n]: daily[f"{n}_gwh"] for n in CORR_SERIES}
    corr = pd.DataFrame(cols).corr(method="pearson")
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        vmin=-1.0,
        vmax=1.0,
        center=0.0,
        cmap="RdBu_r",
        square=True,
        linewidths=0.5,
        cbar_kws={"label": "Pearson r"},
        ax=ax,
    )
    ax.set_title("Correlation of daily generation and demand")
    return save_figure(fig, path)


def make_eda_charts(cfg: Config = DEFAULT_CONFIG) -> list[Path]:
    """Render all EDA figures into artifacts/charts/ and return their paths."""
    apply_style()
    art = Path(cfg.artifacts_dir)
    trends = json.loads((art / "json" / "trends.json").read_text(encoding="utf-8"))
    daily = pd.read_csv(art / "csv" / "daily_dataset.csv", index_col="date", parse_dates=["date"])
    out = charts_dir(cfg)
    return [
        plot_annual_generation(trends, out / FILE_ANNUAL),
        plot_renewable_share(trends, out / FILE_SHARE),
        plot_seasonal_boxplots(daily, out / FILE_SEASONAL),
        plot_correlation_heatmap(daily, out / FILE_HEATMAP),
    ]


# ---------------------------------------------------------------------------
# Forecast figures
# ---------------------------------------------------------------------------

def _models_present(block: dict) -> list[str]:
    """Models with status ok and data, in fixed display order."""
    return [m for m in MODELS if m in block and block[m].get("status") == "ok" and block[m].get("pred")]


def _label(name: str) -> str:
    return LABELS.get(name, name)


def plot_actual_vs_predicted(series: str, block: dict, horizon: int, path: Path) -> Path:
    """One panel per model: actual and predicted daily GWh across all test origins."""
    models = _models_present(block)
    ncols = 2
    nrows = max(1, -(-len(models) // ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 3.2 * nrows), sharex=True, sharey=True, squeeze=False)
    flat = axes.ravel()
    for ax, model in zip(flat, models):
        d = block[model]
        dates = pd.to_datetime(d["dates"])
        actual = np.array(d["actual"], dtype=float)
        pred = np.array(d["pred"], dtype=float)
        # Draw each origin window separately so gaps between origins are not joined.
        for i, start in enumerate(range(0, len(dates), horizon)):
            sl = slice(start, start + horizon)
            ax.plot(dates[sl], actual[sl], color="#222222", linewidth=1.2, label="Actual" if i == 0 else None)
            ax.plot(dates[sl], pred[sl], color=MODEL_COLOURS[model], linewidth=1.2, label="Predicted" if i == 0 else None)
        ax.set_title(MODEL_LABELS[model])
        ax.legend(loc="upper left", frameon=True, fontsize=8)
        ax.tick_params(axis="x", labelrotation=30)
    for ax in flat[len(models):]:
        ax.set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("GWh per day")
    fig.suptitle(f"{_label(series)}: actual versus predicted", fontsize=13)
    fig.tight_layout()
    return save_figure(fig, path)


def plot_residual_histograms(series: str, block: dict, path: Path) -> Path:
    """One panel per model: histogram of forecast residuals (actual minus predicted)."""
    models = _models_present(block)
    ncols = 2
    nrows = max(1, -(-len(models) // ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(10, 3.2 * nrows), sharex=True, squeeze=False)
    flat = axes.ravel()
    all_res = np.concatenate([np.array(block[m]["residual"], dtype=float) for m in models])
    lim = float(np.nanmax(np.abs(all_res))) if all_res.size else 1.0
    bins = np.linspace(-lim, lim, 31)
    for ax, model in zip(flat, models):
        res = np.array(block[model]["residual"], dtype=float)
        res = res[~np.isnan(res)]
        ax.hist(res, bins=bins, color=MODEL_COLOURS[model], edgecolor="white")
        ax.axvline(0.0, color="#222222", linewidth=1.0)
        ax.set_title(f"{MODEL_LABELS[model]} (mean {res.mean():.1f})")
    for ax in flat[len(models):]:
        ax.set_visible(False)
    for ax in axes[-1, :]:
        ax.set_xlabel("Residual (GWh per day)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Count")
    fig.suptitle(f"{_label(series)}: residual distribution", fontsize=13)
    fig.tight_layout()
    return save_figure(fig, path)


def plot_scorecard(metrics: dict, path: Path) -> Path:
    """Grouped bars of overall MAE and RMSE for each model within each series."""
    overall = metrics["overall"]
    series = [s for s in FORECAST_SERIES if s in overall]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=False)
    width = 0.8 / len(MODELS)
    x = np.arange(len(series))
    for ax, key, title in ((axes[0], "mae", "MAE"), (axes[1], "rmse", "RMSE")):
        for j, model in enumerate(MODELS):
            vals = []
            for s_name in series:
                cell = overall[s_name].get(model, {})
                v = cell.get(key) if cell.get("status") == "ok" else None
                vals.append(np.nan if v is None else float(v))
            ax.bar(
                x + (j - (len(MODELS) - 1) / 2) * width,
                vals,
                width,
                color=MODEL_COLOURS[model],
                label=MODEL_LABELS[model],
            )
        ax.set_xticks(x)
        ax.set_xticklabels([_label(s_name) for s_name in series], rotation=15)
        ax.set_title(f"{title} by series and model")
        ax.set_ylabel(f"{title} (GWh per day)")
    axes[0].legend(loc="upper left", frameon=True, fontsize=8)
    fig.tight_layout()
    return save_figure(fig, path)


def make_forecast_charts(cfg: Config = DEFAULT_CONFIG) -> list[Path]:
    """Render forecast figures from forecasts.json and metrics.json."""
    apply_style()
    jdir = Path(cfg.artifacts_dir) / "json"
    forecasts = json.loads((jdir / "forecasts.json").read_text(encoding="utf-8"))
    metrics = json.loads((jdir / "metrics.json").read_text(encoding="utf-8"))
    horizon = int(forecasts["splits"]["horizon_days"])
    out = charts_dir(cfg)
    paths: list[Path] = []
    for name in FORECAST_SERIES:
        block = forecasts["series"].get(name)
        if not block:
            continue
        paths.append(plot_actual_vs_predicted(name, block, horizon, out / f"forecast_{name}_actual_vs_pred.png"))
        paths.append(plot_residual_histograms(name, block, out / f"forecast_{name}_residuals.png"))
    paths.append(plot_scorecard(metrics, out / FILE_SCORECARD))
    return paths


def run_charts(cfg: Config = DEFAULT_CONFIG) -> list[Path]:
    """Entry point for run_all: EDA figures followed by forecast figures."""
    return make_eda_charts(cfg) + make_forecast_charts(cfg)


if __name__ == "__main__":
    for p in run_charts():
        print(p)
