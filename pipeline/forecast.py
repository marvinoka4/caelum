"""Leak-free splits and features for the forecasting benchmark.

Task 5.1 covers `split`, `make_features`, `season_of` and the train-only
`FeatureImputer`. Models, rolling origins, intervals and metrics are added in
later tasks.

Feature policy
--------------
Features for a target use only that target's own past values and calendar
terms. Demand is never a covariate: the demand series switches from the
generation source to NESO after the generation file ends, so it is not one
consistent series across the splits. Total renewables is NaN before its first
valid date (2016-10-30). Such rows are kept here as NaN and handled by
`FeatureImputer` and by the caller dropping rows with a NaN target.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from pipeline.config import DEFAULT_CONFIG, Config

SEASONS = ("winter", "spring", "summer", "autumn")
_MONTH_SEASON = {
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "autumn", 10: "autumn", 11: "autumn",
}
CALENDAR_COLS = ("dow", "month", "dayofyear", "is_weekend", "doy_sin", "doy_cos")


@dataclass(frozen=True)
class Splits:
    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame


def season_of(d) -> str:
    """Meteorological season of a date: winter (DJF), spring, summer (JJA), autumn."""
    return _MONTH_SEASON[pd.Timestamp(d).month]


def _as_ts(d) -> pd.Timestamp:
    return pd.Timestamp(d) if not isinstance(d, date) else pd.Timestamp(d.isoformat())


def split(daily: pd.DataFrame, cfg: Config = DEFAULT_CONFIG) -> Splits:
    """Chronological partition of the daily dataset using the Config boundaries.

    Train is <= train_end, validation is (train_end, val_end], test is
    (val_end, test_end]. Rows after test_end are not part of any split.
    Raises ValueError for unordered boundaries or any empty split.
    """
    train_end, val_end, test_end = _as_ts(cfg.train_end), _as_ts(cfg.val_end), _as_ts(cfg.test_end)
    if not (train_end < val_end < test_end):
        raise ValueError(
            "Split boundaries must satisfy train_end < val_end < test_end, got "
            f"{train_end.date()}, {val_end.date()}, {test_end.date()}"
        )
    df = daily.copy()
    df.index = pd.DatetimeIndex(df.index)
    df = df.sort_index()
    if df.index.has_duplicates:
        raise ValueError("Daily dataset index has duplicate dates")

    train = df[df.index <= train_end]
    val = df[(df.index > train_end) & (df.index <= val_end)]
    test = df[(df.index > val_end) & (df.index <= test_end)]
    for name, part in (("train", train), ("validation", val), ("test", test)):
        if len(part) == 0:
            raise ValueError(f"The {name} split is empty for the configured boundaries")
    return Splits(train=train, val=val, test=test)


def make_features(series: pd.Series, lags=DEFAULT_CONFIG.lags) -> pd.DataFrame:
    """Lag and calendar features for each date of a daily series.

    Lag k at date t is the series value at t - k days (shifted, so only values
    dated before t are used). The series is reindexed to a continuous daily
    index first so a shift always means calendar days. Calendar features depend
    on the date only. The target value itself is not included.
    """
    lags = tuple(int(k) for k in lags)
    if any(k < 1 for k in lags):
        raise ValueError("Lags must be at least 1 day")
    s = series.copy()
    s.index = pd.DatetimeIndex(s.index)
    s = s.sort_index()
    full = pd.date_range(s.index.min(), s.index.max(), freq="D")
    s = s.reindex(full)

    feats = pd.DataFrame(index=full)
    for k in lags:
        feats[f"lag_{k}"] = s.shift(k)
    idx = feats.index
    doy = idx.dayofyear.to_numpy()
    feats["dow"] = idx.dayofweek.to_numpy()
    feats["month"] = idx.month.to_numpy()
    feats["dayofyear"] = doy
    feats["is_weekend"] = (idx.dayofweek.to_numpy() >= 5).astype(int)
    feats["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    feats["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    feats.index.name = series.index.name or "date"
    return feats


class FeatureImputer:
    """Median imputer fitted on the train split only.

    `fit` stores a median per column from the training features. `transform`
    fills NaN with those stored medians and never recomputes them, so values
    in validation or test data cannot influence the fitted parameters.
    """

    def __init__(self) -> None:
        self.medians_: pd.Series | None = None

    def fit(self, train_features: pd.DataFrame) -> "FeatureImputer":
        med = train_features.median(numeric_only=True)
        # A column that is entirely NaN in train falls back to 0.0.
        self.medians_ = med.fillna(0.0)
        return self

    def transform(self, features: pd.DataFrame) -> pd.DataFrame:
        if self.medians_ is None:
            raise ValueError("FeatureImputer must be fitted before transform")
        return features.fillna(self.medians_.reindex(features.columns))

    def fit_transform(self, train_features: pd.DataFrame) -> pd.DataFrame:
        return self.fit(train_features).transform(train_features)


# ---------------------------------------------------------------------------
# Task 5.2: models, hyperparameter selection and rolling origin evaluation
# ---------------------------------------------------------------------------
import logging
import warnings

#: Statistical models (ARIMA, SARIMA) are fitted on the most recent days only,
#: which keeps the refit at every origin fast and loses little for a 7 day cycle.
STAT_FIT_WINDOW_DAYS = 730
MODEL_NAMES = ("seasonal_naive", "arima", "sarima", "prophet", "lightgbm")


@dataclass(frozen=True)
class Origin:
    """One forecast origin: forecasts cover `dates`; training uses dates < `start`."""

    start: pd.Timestamp
    dates: pd.DatetimeIndex


def rolling_origins(test_index, step: int, horizon: int) -> list[Origin]:
    """Origins across a test index, one every `step` days, each with `horizon` days.

    The first origin starts at the first test date. Origins whose full horizon
    does not fit inside the test index are dropped, so no forecast date lies
    outside the test split.
    """
    if step < 1 or horizon < 1:
        raise ValueError("step and horizon must be at least 1")
    idx = pd.DatetimeIndex(test_index).sort_values()
    if len(idx) == 0:
        return []
    first, last = idx[0], idx[-1]
    origins: list[Origin] = []
    start = first
    while True:
        dates = pd.date_range(start, periods=horizon, freq="D")
        if dates[-1] > last:
            break
        origins.append(Origin(start=start, dates=dates))
        start = start + pd.Timedelta(days=step)
    return origins


def _prepare_series(train: pd.Series) -> pd.Series:
    """Drop NaN, make the index a continuous daily index and fill interior gaps
    by linear interpolation. Uses only the values already in `train`."""
    s = train.dropna().astype(float).copy()
    s.index = pd.DatetimeIndex(s.index)
    s = s.sort_index()
    if len(s) == 0:
        raise ValueError("Training series has no valid values")
    full = pd.date_range(s.index.min(), s.index.max(), freq="D")
    return s.reindex(full).interpolate(method="linear")


def _seasonal_naive(s: pd.Series, horizon: int, period: int) -> np.ndarray:
    if len(s) < period:
        raise ValueError(f"Seasonal naive needs at least {period} days of history")
    last = s.to_numpy()[-period:]
    return np.array([last[h % period] for h in range(horizon)], dtype=float)


def _sarimax(s: pd.Series, horizon: int, order, seasonal_order, seed: int) -> np.ndarray:
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    y = s.iloc[-STAT_FIT_WINDOW_DAYS:]
    trend = "c" if (order[1] == 0 and seasonal_order[1] == 0) else None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = SARIMAX(
            y.to_numpy(), order=order, seasonal_order=seasonal_order, trend=trend,
            enforce_stationarity=False, enforce_invertibility=False,
        )
        res = model.fit(disp=False, maxiter=50)
        out = np.asarray(res.forecast(horizon), dtype=float)
    if not np.all(np.isfinite(out)):
        raise ValueError("Non-finite forecast")
    return out


def _prophet(s: pd.Series, horizon: int, seed: int) -> np.ndarray:
    from prophet import Prophet

    for name in ("prophet", "cmdstanpy"):
        lg = logging.getLogger(name)
        lg.setLevel(logging.CRITICAL)
        lg.propagate = False
    np.random.seed(seed)
    df = pd.DataFrame({"ds": s.index, "y": s.to_numpy()})
    m = Prophet(
        uncertainty_samples=0,
        daily_seasonality=False,
        weekly_seasonality=True,
        yearly_seasonality=True,
    )
    m.fit(df, seed=seed)
    future = pd.DataFrame({"ds": pd.date_range(s.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")})
    return m.predict(future)["yhat"].to_numpy(dtype=float)


def _lightgbm(s: pd.Series, horizon: int, cfg: Config) -> np.ndarray:
    import lightgbm as lgb

    feats = make_features(s, cfg.lags)
    imputer = FeatureImputer().fit(feats)  # train rows only
    X = imputer.transform(feats)
    y = s.reindex(X.index)
    ok = y.notna()
    params = dict(cfg.lightgbm_params)
    params.update(random_state=cfg.seed, seed=cfg.seed, verbose=-1)
    model = lgb.LGBMRegressor(**params)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[ok], y[ok])

    future = pd.date_range(s.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    ext = s.reindex(pd.date_range(s.index[0], future[-1], freq="D"))
    preds = np.empty(horizon, dtype=float)
    for i, d in enumerate(future):
        row = imputer.transform(make_features(ext, cfg.lags).loc[[d]])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            preds[i] = float(model.predict(row[X.columns])[0])
        ext.loc[d] = preds[i]  # recursive step: forecast feeds later lags
    return preds


def candidate_params(model_name: str, cfg: Config = DEFAULT_CONFIG) -> list[dict]:
    """Hyperparameter candidates (2 to 3) for models that are tuned."""
    if model_name == "arima":
        return [{"order": tuple(o)} for o in cfg.arima_orders]
    if model_name == "sarima":
        return [
            {"order": tuple(o), "seasonal_order": tuple(so) + (cfg.seasonal_period,)}
            for o, so in zip(cfg.sarima_orders, cfg.sarima_seasonal_orders)
        ]
    return [{}]


def fit_predict(model_name: str, train: pd.Series, horizon: int,
                cfg: Config = DEFAULT_CONFIG, params: dict | None = None) -> np.ndarray:
    """Fit `model_name` on `train` only and forecast the next `horizon` days.

    Returns raw (unclipped) point forecasts. Raises on a failed fit; callers
    that must continue use `safe_fit_predict`.
    """
    if model_name not in MODEL_NAMES:
        raise ValueError(f"Unknown model: {model_name}")
    s = _prepare_series(train)
    p = dict(params) if params else (candidate_params(model_name, cfg)[0])
    if model_name == "seasonal_naive":
        return _seasonal_naive(s, horizon, cfg.seasonal_period)
    if model_name == "arima":
        return _sarimax(s, horizon, p["order"], (0, 0, 0, 0), cfg.seed)
    if model_name == "sarima":
        return _sarimax(s, horizon, p["order"], p["seasonal_order"], cfg.seed)
    if model_name == "prophet":
        return _prophet(s, horizon, cfg.seed)
    return _lightgbm(s, horizon, cfg)


def safe_fit_predict(model_name: str, train: pd.Series, horizon: int,
                     cfg: Config = DEFAULT_CONFIG, params: dict | None = None):
    """Return (forecast or None, failure message or None). Never raises."""
    try:
        return fit_predict(model_name, train, horizon, cfg, params), None
    except Exception as exc:  # noqa: BLE001 - failures are recorded, run continues
        return None, f"{type(exc).__name__}: {exc}"


def _rmse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def select_params(model_name: str, series: pd.Series, splits: Splits,
                  cfg: Config = DEFAULT_CONFIG) -> dict:
    """Pick hyperparameters by validation RMSE using validation origins only.

    Candidates are scored with the same rolling origin scheme on the validation
    split. At each origin the model sees only data before that origin, and the
    test split is never touched. Raises if every candidate fails.
    """
    cands = candidate_params(model_name, cfg)
    if len(cands) == 1:
        return cands[0]
    val_idx = splits.val.index
    origins = rolling_origins(val_idx, cfg.origin_step_days, cfg.horizon_days)
    val_end = val_idx.max()
    hist = series[series.index <= val_end]
    best, best_score, last_msg = None, np.inf, "no origins"
    for cand in cands:
        errs = []
        failed = False
        for o in origins:
            train = hist[hist.index < o.start]
            actual = hist.reindex(o.dates)
            pred, msg = safe_fit_predict(model_name, train, len(o.dates), cfg, cand)
            if pred is None:
                failed, last_msg = True, msg
                break
            ok = actual.notna().to_numpy()
            if ok.any():
                errs.append((pred[ok] - actual.to_numpy()[ok]) ** 2)
        if failed or not errs:
            continue
        score = float(np.sqrt(np.mean(np.concatenate(errs))))
        if score < best_score:
            best, best_score = cand, score
    if best is None:
        raise RuntimeError(f"All {model_name} candidates failed on validation: {last_msg}")
    return best


def rolling_forecast(model_name: str, series: pd.Series, splits: Splits,
                     cfg: Config = DEFAULT_CONFIG, params: dict | None = None) -> dict:
    """Rolling origin forecasts over the test split, refitting at every origin.

    `series` is the target with NaN rows dropped. For each origin the model is
    fitted on values dated before the origin only. Returns
    `{"status": "ok", "origins": [...]}` or `{"status": "failed", "message": ...}`
    when any origin fails to fit.
    """
    series = series.dropna()
    origins = rolling_origins(splits.test.index, cfg.origin_step_days, cfg.horizon_days)
    out = []
    for o in origins:
        train = series[series.index < o.start]
        pred, msg = safe_fit_predict(model_name, train, len(o.dates), cfg, params)
        if pred is None:
            return {"status": "failed", "message": msg}
        out.append({
            "origin": o.start,
            "dates": o.dates,
            "pred": pred,
            "actual": series.reindex(o.dates).to_numpy(dtype=float),
        })
    return {"status": "ok", "origins": out}


def evaluate_model(model_name: str, series: pd.Series, splits: Splits,
                   cfg: Config = DEFAULT_CONFIG) -> dict:
    """Select hyperparameters on validation, then run the test rolling origins.

    Failures at either stage are returned as `{"status": "failed", "message"}`.
    """
    series = series.dropna()
    try:
        params = select_params(model_name, series, splits, cfg)
    except Exception as exc:  # noqa: BLE001
        return {"status": "failed", "message": f"{type(exc).__name__}: {exc}"}
    res = rolling_forecast(model_name, series, splits, cfg, params)
    res["params"] = params
    return res


# ---------------------------------------------------------------------------
# Task 5.3: intervals, clipping, metrics and the benchmark runner
# ---------------------------------------------------------------------------
import json
import sys
import time
from pathlib import Path

#: Targets are modelled as daily energy in GWh (the `<target>_gwh` column).
TARGET_UNIT = "GWh/day"


def clip_zero(x) -> np.ndarray:
    """Generation cannot be negative, so clip at 0.0."""
    return np.maximum(np.asarray(x, dtype=float), 0.0)


def conformal_interval(point, abs_residuals, alpha: float = DEFAULT_CONFIG.interval_alpha):
    """Split conformal interval around point forecasts.

    The half width is the ceil((n + 1) * (1 - alpha)) / n empirical quantile of
    the absolute calibration residuals (capped at the maximum for small n).
    Points are clipped at 0 first. The lower bound is clipped at 0, so
    0 <= lower <= point <= upper.
    """
    res = np.asarray(abs_residuals, dtype=float)
    res = res[np.isfinite(res)]
    if len(res) == 0:
        raise ValueError("Conformal interval needs at least one calibration residual")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    n = len(res)
    level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    q = float(np.quantile(np.abs(res), level, method="higher"))
    p = clip_zero(point)
    return np.maximum(p - q, 0.0), p + q


def metrics(actual, pred) -> dict:
    """RMSE and MAE of equal length arrays."""
    a, p = np.asarray(actual, dtype=float), np.asarray(pred, dtype=float)
    if a.shape != p.shape or a.size == 0:
        raise ValueError("actual and pred must be non-empty and of equal length")
    err = a - p
    return {"rmse": float(np.sqrt(np.mean(err ** 2))), "mae": float(np.mean(np.abs(err)))}


def seasonal_metrics(dates, actual, pred) -> dict:
    """Metrics per meteorological season, with the point count `n` for each."""
    seasons = np.array([season_of(d) for d in pd.DatetimeIndex(dates)])
    a, p = np.asarray(actual, dtype=float), np.asarray(pred, dtype=float)
    out = {}
    for s in SEASONS:
        m = seasons == s
        if m.any():
            out[s] = {**metrics(a[m], p[m]), "n": int(m.sum())}
    return out


def _flatten(origins: list[dict]):
    """Concatenate origin results, dropping points with no actual value."""
    dates = np.concatenate([np.asarray(o["dates"].values) for o in origins])
    actual = np.concatenate([o["actual"] for o in origins])
    pred = np.concatenate([o["pred"] for o in origins])
    ok = np.isfinite(actual)
    return pd.DatetimeIndex(dates[ok]), actual[ok], clip_zero(pred[ok])


def _validation_residuals(model_name: str, series: pd.Series, splits: Splits,
                          cfg: Config, params: dict) -> np.ndarray:
    """Absolute residuals of clipped forecasts over rolling origins on the
    validation split. Only data before each validation origin is used."""
    val_end = splits.val.index.max()
    hist = series[series.index <= val_end]
    val_splits = Splits(train=splits.train, val=splits.val, test=splits.val)
    res = rolling_forecast(model_name, hist, val_splits, cfg, params)
    if res["status"] != "ok":
        raise RuntimeError(f"Validation forecasts failed: {res['message']}")
    _, a, p = _flatten(res["origins"])
    if len(a) == 0:
        raise RuntimeError("No validation actuals for calibration")
    return np.abs(a - p)


def _round(x, nd: int):
    if isinstance(x, dict):
        return {k: _round(v, nd) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v, nd) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), nd)
    return x


@dataclass(frozen=True)
class BenchmarkResult:
    forecasts: dict  # content of forecasts.json
    metrics: dict    # content of metrics.json


def run_benchmark(daily: pd.DataFrame, cfg: Config = DEFAULT_CONFIG, verbose: bool = False) -> BenchmarkResult:
    """Run every model on every target and build forecasts.json and metrics.json content.

    Per target and model: tune on validation, calibrate conformal intervals on
    validation residuals, then forecast the test split with rolling origins.
    A failed model is recorded and the run continues. No timestamps are stored.
    """
    df = daily.copy()
    if "date" in df.columns:
        df = df.set_index("date")
    df.index = pd.DatetimeIndex(df.index)
    splits = split(df, cfg)
    origins = rolling_origins(splits.test.index, cfg.origin_step_days, cfg.horizon_days)

    f_series: dict = {}
    overall: dict = {}
    by_season: dict = {}
    coverage: dict = {}
    failures: list = []
    nd = cfg.json_precision

    for target in cfg.targets:
        col = f"{target}_gwh"
        if col not in df.columns:
            raise ValueError(f"Daily dataset is missing column: {col}")
        series = df[col].dropna()
        f_series[target], overall[target], by_season[target], coverage[target] = {}, {}, {}, {}
        for model in cfg.models:
            t0 = time.time()
            res = evaluate_model(model, series, splits, cfg)
            if res["status"] == "ok":
                try:
                    cal = _validation_residuals(model, series, splits, cfg, res["params"])
                except Exception as exc:  # noqa: BLE001
                    res = {"status": "failed", "message": f"{type(exc).__name__}: {exc}"}
            if res["status"] != "ok":
                f_series[target][model] = {"status": "failed", "message": res["message"]}
                overall[target][model] = {"status": "failed"}
                failures.append({"target": target, "model": model, "message": res["message"]})
            else:
                dates, actual, pred = _flatten(res["origins"])
                lower, upper = conformal_interval(pred, cal, cfg.interval_alpha)
                inside = (actual >= lower) & (actual <= upper)
                f_series[target][model] = {
                    "status": "ok",
                    "dates": [d.date().isoformat() for d in dates],
                    "actual": actual.tolist(),
                    "pred": pred.tolist(),
                    "lower": lower.tolist(),
                    "upper": upper.tolist(),
                    "residual": (actual - pred).tolist(),
                }
                overall[target][model] = {"status": "ok", **metrics(actual, pred), "n": int(len(actual))}
                by_season[target][model] = seasonal_metrics(dates, actual, pred)
                coverage[target][model] = float(np.mean(inside))
            if verbose:
                print(f"{target:17s} {model:15s} {f_series[target][model]['status']:6s} "
                      f"{time.time() - t0:6.1f}s", file=sys.stderr, flush=True)

    forecasts = {
        "splits": {
            "train_end": cfg.train_end.isoformat(),
            "val_end": cfg.val_end.isoformat(),
            "test_end": cfg.test_end.isoformat(),
            "unit": TARGET_UNIT,
            "interval_alpha": cfg.interval_alpha,
            "origin_step_days": cfg.origin_step_days,
            "horizon_days": cfg.horizon_days,
        },
        "origins": [o.start.date().isoformat() for o in origins],
        "series": f_series,
    }
    met = {"overall": overall, "by_season": by_season, "coverage": coverage, "failures": failures}
    return BenchmarkResult(forecasts=_round(forecasts, nd), metrics=_round(met, nd))


def write_benchmark_json(result: BenchmarkResult, out_dir: Path | None = None) -> None:
    """Write sorted key JSON without timestamps (export.py will replace this in task 7.1)."""
    out = Path(out_dir) if out_dir else DEFAULT_CONFIG.artifacts_dir / "json"
    out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("forecasts.json", result.forecasts), ("metrics.json", result.metrics)):
        (out / name).write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    _t = time.time()
    _daily = pd.read_csv(DEFAULT_CONFIG.artifacts_dir / "csv" / "daily_dataset.csv", parse_dates=["date"])
    _res = run_benchmark(_daily, DEFAULT_CONFIG, verbose=True)
    write_benchmark_json(_res)
    print(f"total runtime {time.time() - _t:.1f}s", file=sys.stderr)
