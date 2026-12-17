"""Single source of settings for the Caelum pipeline.

Column names and split boundaries marked PROVISIONAL are confirmed against the
real source files in task 1.2 and updated here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    # Paths
    gen_csv: Path = ROOT / "sources" / "gridwatch.csv"
    neso_csv: Path = ROOT / "sources" / "demanddataupdate_2026.csv"
    artifacts_dir: Path = ROOT / "artifacts"
    web_data_dir: Path = ROOT / "web" / "public" / "data"

    # Determinism
    seed: int = 42
    json_precision: int = 4

    # Cleaning
    duplicate_rule: str = "last"
    iqr_k: float = 1.5
    zscore_threshold: float = 3.0
    anomaly_zscore: float = 2.5
    # The 2025-03-17 to 2025-03-20 outage leaves 4 consecutive missing days (17 and 20
    # are partial and fall below min_day_coverage), so the limit must be at least 4.
    max_impute_gap_days: int = 4
    min_day_coverage: float = 0.9

    # Column names confirmed against the source files in task 1.2.
    # Generation file headers have a leading space after each comma; strip names on load.
    gen_timestamp_col: str = "timestamp"
    neso_date_col: str = "SETTLEMENT_DATE"
    neso_period_col: str = "SETTLEMENT_PERIOD"
    neso_demand_col: str = "ND"

    # Split boundaries confirmed in task 1.2 (generation data spans 2011-05-27 to
    # 2026-12-17; 2011 and 2026 are partial years, so the splits use calendar years
    # 2012 to 2025). Train is <= train_end, validation is (train_end, val_end],
    # test is (val_end, test_end]. Validation and test are each 12 months.
    train_end: date = date(2023, 12, 31)
    val_end: date = date(2024, 12, 31)
    test_end: date = date(2025, 12, 31)

    # Evaluation
    origin_step_days: int = 30
    horizon_days: int = 14
    seasonal_period: int = 7
    interval_alpha: float = 0.1
    lags: tuple[int, ...] = (1, 2, 7, 14, 28)

    # Targets and models
    targets: tuple[str, ...] = (
        "total_renewables",
        "wind",
        "solar",
        "hydro",
        "biomass",
    )
    models: tuple[str, ...] = (
        "seasonal_naive",
        "arima",
        "sarima",
        "prophet",
        "lightgbm",
    )
    arima_orders: tuple[tuple[int, int, int], ...] = ((1, 0, 1), (2, 0, 1), (1, 1, 1))
    sarima_orders: tuple[tuple[int, int, int], ...] = ((1, 0, 1), (1, 1, 1))
    sarima_seasonal_orders: tuple[tuple[int, int, int], ...] = ((1, 0, 1), (1, 1, 0))
    lightgbm_params: dict = field(
        default_factory=lambda: {
            "n_estimators": 200,
            "learning_rate": 0.05,
            "num_leaves": 31,
            "n_jobs": 1,
            "deterministic": True,
            "force_row_wise": True,
        }
    )


DEFAULT_CONFIG = Config()
