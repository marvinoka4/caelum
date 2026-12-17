"""Artefact verification suite (Requirements 9.1 to 9.6 and 15.4).

These tests read the generated artefacts in `artifacts/`, `web/` and `docs/`.
"""
from __future__ import annotations

import json
import math
import os
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline.forecast import season_of

ROOT = Path(__file__).resolve().parent.parent
JSON_DIR = ROOT / "artifacts" / "json"
CSV_DIR = ROOT / "artifacts" / "csv"
CHART_DIR = ROOT / "artifacts" / "charts"
WEB_DIR = ROOT / "web"
WEB_DATA_DIR = WEB_DIR / "public" / "data"
DOCS_DIR = ROOT / "docs"

REQUIRED_JSON = {
    "summary.json": {"date_range", "series", "headline_findings"},
    "trends.json": {"annual_gwh", "excluded_years", "renewable_share", "seasonal", "anomalies", "wind_2021", "monthly"},
    "correlations.json": {"pearson_vs_demand", "n_obs"},
    "forecasts.json": {"splits", "origins", "series"},
    "metrics.json": {"overall", "by_season", "coverage", "failures"},
    "methodology.json": None,  # free-form, checked separately
}
FORECAST_FIELDS = {"dates", "actual", "pred", "lower", "upper", "residual", "status"}
DASHES = ("\u2014", "\u2013")  # em dash, en dash
EXCLUDED_DIRS = {"node_modules", ".next", "out"}
EXCLUDED_FILES = {"package-lock.json"}
TEXT_SUFFIXES = {
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".css", ".json", ".md", ".mdx", ".html", ".txt",
    ".csv", ".yml", ".yaml", ".svg",
}
RMSE_MAE_TOL = 5e-4  # stored values are rounded to 4 decimals


def _load(name: str) -> dict:
    return json.loads((JSON_DIR / name).read_text(encoding="utf-8"))


def _iter_files(base: Path):
    """Yield text files under base, skipping excluded directories and files."""
    if not base.exists():
        return
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for fn in filenames:
            p = Path(dirpath) / fn
            if fn in EXCLUDED_FILES or p.suffix.lower() not in TEXT_SUFFIXES:
                continue
            yield p


def _walk_numbers(x, where="$"):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk_numbers(v, f"{where}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _walk_numbers(v, f"{where}[{i}]")
    elif isinstance(x, float):
        yield where, x


def _ok_models(forecasts: dict):
    for target, models in forecasts["series"].items():
        for model, s in models.items():
            if s["status"] == "ok":
                yield target, model, s


# ---- 9.1 existence and schema -------------------------------------------------

@pytest.mark.parametrize("name", sorted(REQUIRED_JSON))
def test_required_json_exists_and_matches_schema(name):
    path = JSON_DIR / name
    assert path.is_file(), f"Missing artefact {name}"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    expected = REQUIRED_JSON[name]
    if expected is not None:
        assert set(data) == expected
    else:
        for key in ("attribution", "datasets", "evaluation", "models", "splits", "seed", "libraries"):
            assert key in data, f"methodology.json lacks {key}"


def test_forecasts_and_metrics_schema():
    f, m = _load("forecasts.json"), _load("metrics.json")
    assert isinstance(f["origins"], list) and f["origins"]
    targets = set(f["series"])
    assert targets == set(m["overall"]) == set(m["by_season"]) == set(m["coverage"])
    for target, models in f["series"].items():
        assert set(models) == set(m["overall"][target])
        for model, s in models.items():
            assert s["status"] in {"ok", "failed"}
            if s["status"] != "ok":
                continue
            assert FORECAST_FIELDS <= set(s)
            n = len(s["dates"])
            assert n > 0
            for key in ("actual", "pred", "lower", "upper", "residual"):
                assert len(s[key]) == n, f"{target}/{model}/{key} length"
            assert set(m["by_season"][target][model]) <= {"winter", "spring", "summer", "autumn"}
            assert 0.0 <= m["coverage"][target][model] <= 1.0
            assert m["overall"][target][model]["n"] == n
    assert len(m["failures"]) == sum(
        1 for t in f["series"].values() for s in t.values() if s["status"] != "ok"
    )


def test_web_data_matches_artifacts():
    for name in REQUIRED_JSON:
        web = WEB_DATA_DIR / name
        assert web.is_file(), f"Missing web copy of {name}"
        assert web.read_bytes() == (JSON_DIR / name).read_bytes(), f"Stale web copy of {name}"


# ---- 9.2 finite numbers --------------------------------------------------------

@pytest.mark.parametrize("name", sorted(REQUIRED_JSON))
def test_json_has_no_nan_or_infinity(name):
    text = (JSON_DIR / name).read_text(encoding="utf-8")

    def reject(token):
        raise AssertionError(f"Non-finite constant {token} in {name}")

    data = json.loads(text, parse_constant=reject)
    for where, v in _walk_numbers(data):
        assert math.isfinite(v), f"Non-finite number at {where} in {name}"


# ---- 9.3 split chronology ------------------------------------------------------

def test_splits_are_ordered_and_non_overlapping():
    f, meth = _load("forecasts.json"), _load("methodology.json")
    sp = f["splits"]
    train_end, val_end, test_end = (date.fromisoformat(sp[k]) for k in ("train_end", "val_end", "test_end"))
    assert train_end < val_end < test_end
    assert {k: sp[k] for k in ("train_end", "val_end", "test_end")} == meth["splits"]

    # Train is <= train_end, validation is (train_end, val_end], test is (val_end, test_end].
    for origin in f["origins"]:
        assert val_end < date.fromisoformat(origin) <= test_end
    assert f["origins"] == sorted(set(f["origins"]))
    for target, model, s in _ok_models(f):
        dates = [date.fromisoformat(d) for d in s["dates"]]
        assert all(val_end < d <= test_end for d in dates), f"{target}/{model} leaves the test split"
        assert all(a < b for a, b in zip(dates, dates[1:])), f"{target}/{model} dates not strictly increasing"


# ---- 9.4 recomputed RMSE and MAE ----------------------------------------------

def test_rmse_and_mae_reproducible_from_stored_forecasts():
    f, m = _load("forecasts.json"), _load("metrics.json")
    checked = 0
    for target, model, s in _ok_models(f):
        actual, pred = np.array(s["actual"]), np.array(s["pred"])
        err = actual - pred
        rmse, mae = float(np.sqrt(np.mean(err ** 2))), float(np.mean(np.abs(err)))
        stored = m["overall"][target][model]
        assert abs(rmse - stored["rmse"]) <= RMSE_MAE_TOL, f"RMSE {target}/{model}"
        assert abs(mae - stored["mae"]) <= RMSE_MAE_TOL, f"MAE {target}/{model}"
        # Stored residuals must equal actual minus pred.
        assert np.allclose(np.array(s["residual"]), err, atol=RMSE_MAE_TOL)

        seasons = np.array([season_of(date.fromisoformat(d)) for d in s["dates"]])
        for season, sm in m["by_season"][target][model].items():
            mask = seasons == season
            assert int(mask.sum()) == sm["n"], f"n {target}/{model}/{season}"
            e = err[mask]
            assert abs(float(np.sqrt(np.mean(e ** 2))) - sm["rmse"]) <= RMSE_MAE_TOL
            assert abs(float(np.mean(np.abs(e))) - sm["mae"]) <= RMSE_MAE_TOL
        checked += 1
    assert checked > 0


# ---- 9.5 PNG resolution --------------------------------------------------------

def test_png_artifacts_are_300_dpi():
    pngs = sorted(CHART_DIR.glob("*.png"))
    assert pngs, "No PNG artefacts found"
    for p in pngs:
        with Image.open(p) as im:
            dpi = im.info.get("dpi")
            assert dpi is not None, f"{p.name} has no DPI metadata"
            # PIL reports 299.9994 because PNG stores pixels per metre.
            assert round(dpi[0]) == 300 and round(dpi[1]) == 300, f"{p.name} DPI {dpi}"


# ---- 9.6 and 15.4 text scans ---------------------------------------------------

def _dash_hits(paths):
    hits = []
    for p in paths:
        text = p.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            if any(d in line for d in DASHES):
                hits.append(f"{p.relative_to(ROOT)}:{lineno}")
    return hits


def test_no_dash_characters_in_generated_text():
    paths = list(_iter_files(ROOT / "artifacts"))
    paths += list(_iter_files(DOCS_DIR))  # docs/verified-results.md is included once it exists
    hits = _dash_hits(paths)
    assert not hits, f"Dash characters found: {hits}"


def test_no_dash_characters_in_web_source():
    hits = _dash_hits(_iter_files(WEB_DIR))
    assert not hits, f"Dash characters found: {hits}"


def test_no_gridwatch_string_under_web():
    hits = []
    for p in _iter_files(WEB_DIR):
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "gridwatch" in line.lower():
                hits.append(f"{p.relative_to(ROOT)}:{lineno}")
    assert not hits, f"gridwatch found: {hits}"
