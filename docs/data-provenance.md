# Data provenance

This document records the two source files used by the Caelum pipeline, what was found when they were inspected (task 1.2), and the attribution required for the underlying open data. The files are read only and are not committed to the repository (`sources/` is git-ignored).

## Source files

| File | Role | Rows | Columns |
| --- | --- | --- | --- |
| `sources/gridwatch.csv` | Generation by fuel type, plus system demand and frequency | 1,632,608 | 26 |
| `sources/demanddataupdate_2026.csv` | NESO historic demand data, half hourly | 15,840 | 23 |

### `gridwatch.csv` (generation)

- Origin: a GridWatch style export of GB electricity generation by fuel type. The underlying data comes from Elexon (Balancing Mechanism Reporting Service, BMRS) for transmission connected generation, and from the University of Sheffield PV_Live service for solar.
- Header: comma separated, with a space after each comma. Column names must be stripped of whitespace on load.
- Columns: `id`, `timestamp`, `demand`, `frequency`, `coal`, `nuclear`, `ccgt`, `wind`, `pumped`, `hydro`, `biomass`, `oil`, `solar`, `ocgt`, `french_ict`, `dutch_ict`, `irish_ict`, `ew_ict`, `nemo`, `other`, `north_south`, `scotland_england`, `ifa2`, `intelec_ict`, `nsl`, `vkl_ict`.
- Timestamp column: `timestamp`, format `YYYY-MM-DD HH:MM:SS`. All 1,632,608 values parse. All rows have 26 fields. The file is in ascending time order.
- Date range: 2011-05-27 15:50:04 to 2026-12-17 17:30:33.
- Sampling interval: about 5 minutes (modal gap 5 minutes, 1,578,877 of 1,632,607 gaps). The interval is irregular, with gaps of 2 to 10 minutes common, so daily aggregation uses the mean of MW values, not a count of rows.
- Duplicate timestamps: 62 rows repeat the preceding timestamp.
- Largest gap: one gap longer than a day, from 2025-03-17 19:05:32 to 2025-03-20 19:20:32.
- Partial years: 2011 starts on 27 May and 2026 ends on 17 December. 2012 to 2025 are complete calendar years.
- Rows per year: 2011 62,690; 2012 105,255; 2013 104,728; 2014 104,847; 2015 104,875; 2016 104,860; 2017 105,031; 2018 104,988; 2019 104,916; 2020 105,408; 2021 105,102; 2022 105,064; 2023 105,021; 2024 105,105; 2025 103,721; 2026 100,997.
- Fuel columns that start later than the file start (for example `biomass`, `solar`, interconnector columns) hold 0 before they were reported. The ingestion step must find each column's first valid date and must not impute before it (Requirements 4.3 to 4.6).

### `demanddataupdate_2026.csv` (NESO demand)

- Origin: NESO Data Portal, Historic Demand Data, 2026 file.
- Columns: `SETTLEMENT_DATE`, `SETTLEMENT_PERIOD`, `ND`, `FORECAST_ACTUAL_INDICATOR`, `TSD`, `ENGLAND_WALES_DEMAND`, `EMBEDDED_WIND_GENERATION`, `EMBEDDED_WIND_CAPACITY`, `EMBEDDED_SOLAR_GENERATION`, `EMBEDDED_SOLAR_CAPACITY`, `NON_BM_STOR`, `PUMP_STORAGE_PUMPING`, `SCOTTISH_TRANSFER`, `IFA_FLOW`, `IFA2_FLOW`, `BRITNED_FLOW`, `MOYLE_FLOW`, `EAST_WEST_FLOW`, `NEMO_FLOW`, `NSL_FLOW`, `ELECLINK_FLOW`, `VIKING_FLOW`, `GREENLINK_FLOW`.
- Date range: 2026-01-01 to 2026-11-26 (330 settlement days). It does not overlap the 2012 to 2025 split years.
- Sampling interval: half hourly, settlement periods 1 to 48. 328 days have 48 periods, one has 46 (clock change in spring) and one has 50 (clock change in autumn). No duplicate (date, period) pairs and no empty `ND` values.
- Confirmed columns used by the pipeline:
  - Settlement date: `SETTLEMENT_DATE` (`YYYY-MM-DD`, GB local date).
  - Settlement period: `SETTLEMENT_PERIOD` (integer, 1 to 50).
  - National demand: `ND` (MW).
- UTC conversion: period 1 starts at 00:00 local time on the settlement date. Build the timestamp as local midnight plus 30 minutes times (period minus 1), localised to Europe/London, then converted to UTC.

## Locked configuration

These values are stored in `pipeline/config.py`.

| Setting | Value |
| --- | --- |
| `gen_timestamp_col` | `timestamp` |
| `neso_date_col` | `SETTLEMENT_DATE` |
| `neso_period_col` | `SETTLEMENT_PERIOD` |
| `neso_demand_col` | `ND` |
| `train_end` | 2023-12-31 |
| `val_end` | 2024-12-31 |
| `test_end` | 2025-12-31 |

Split rationale: train is 2012-01-01 to 2023-12-31 (the 2011 partial year is also in train), validation is calendar year 2024, and test is calendar year 2025. Each of validation and test spans 12 months, which gives about 12 rolling origins at the 30 day step. Data after 2025-12-31 (partial 2026) is outside the test end and is not used in evaluation.

Finding that affects the demand merge: the NESO file covers only 2026, which lies after the test end. Demand cross-checks against the generation file's `demand` column (Requirement 4.7 and 4.8) can therefore only be run on the 2026 overlap, and a NESO derived demand series cannot serve as a covariate across the train, validation and test splits. The generation file's own `demand` column covers the full period.

## Attribution

The underlying open data is attributed to:

- Elexon: generation data from the Balancing Mechanism Reporting Service (BMRS).
- University of Sheffield: PV_Live solar generation estimates.
- NESO (National Energy System Operator): historic demand data.

The web app and thesis pack attribute these sources and describe the inputs by generic dataset labels. Raw source file names appear only in this document and in `pipeline/config.py`, and not in exported artefacts or the web app (Requirement 13.7 requires the exact file names here).
