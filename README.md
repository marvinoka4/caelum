# Caelum

Verified analysis of UK renewable electricity generation. A deterministic Python pipeline cleans open data, explores trends, benchmarks forecasting models and writes JSON, CSV and chart artefacts. A static Next.js app reads only those JSON artefacts and presents them.

## What it does

- **Overview:** monthly generation by source (wind, solar, hydro, biomass) against demand, renewable share of demand, and winter versus summer comparisons, with season, source and year filters.
- **Forecast Benchmark:** five models (seasonal naive, ARIMA, SARIMA, Prophet, LightGBM) compared per source with rolling-origin evaluation, RMSE and MAE scorecards, prediction intervals and residual diagnostics.
- **Methodology:** data provenance, cleaning audit, chronological split strategy, findings and reproducibility details.

## Principles

1. Every reported number comes from an executed computation on the source files. Nothing is typed in.
2. The web app holds no result values. It reads `web/public/data/*.json` only.
3. Splits are chronological (train, validation, test). Scalers, imputers and encoders are fitted on train only, and lag features use earlier dates only.
4. The same inputs and config give byte-identical JSON and CSV (fixed seed, deterministic LightGBM, sorted keys, fixed rounding).

The full rule set lives in [`CLAUDE.md`](CLAUDE.md).

## Repository layout

```
pipeline/   ingest, eda, forecast, charts, export, thesis pack, run_all, config
artifacts/  json/ csv/ charts/ (generated)
tests/      pytest and Hypothesis tests
docs/       data-provenance.md, verified-results.md
web/        Next.js App Router, TypeScript, Tailwind CSS v4, static export
sources/    raw CSVs (git-ignored, never committed)
```

## Getting started

### Pipeline

Requires Python 3.11.

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.run_all
```

`run_all` runs ingest, EDA, forecasting, charts, export, the thesis pack and the tests. Defaults (seed, rolling origin step, horizon) are in `pipeline/config.py`.

The raw input CSVs are not in the repository. Place them in `sources/` as described in [`docs/data-provenance.md`](docs/data-provenance.md).

### Tests

```
PYTHONPATH=. .venv/bin/pytest -q     # Python suite
cd web && npm test                   # Vitest suite
```

### Web app

Requires Node.js and npm.

```
cd web
npm ci
npm run dev       # local development server
npm run build     # static export to web/out
```

The app is deployed from `web/` as a static export (see `web/vercel.json`).

## Data and attribution

This work builds on open data from Elexon, the University of Sheffield (PV_Live) and NESO. See [`docs/data-provenance.md`](docs/data-provenance.md) for sources, checksums and cleaning decisions, and [`docs/verified-results.md`](docs/verified-results.md) for the generated results.
