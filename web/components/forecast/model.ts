import { DataLoadError } from "@/lib/data";
import type { ForecastsData, MetricsData } from "@/lib/types";

export interface Scores {
  rmse: number;
  mae: number;
  n: number;
}

export type Season = "winter" | "spring" | "summer" | "autumn";
export const SEASON_ORDER: readonly Season[] = ["winter", "spring", "summer", "autumn"];

export interface OkSeries {
  status: "ok";
  dates: string[];
  actual: number[];
  pred: number[];
  lower: number[];
  upper: number[];
  residual: number[];
}
export interface FailedSeries {
  status: "failed";
  message: string;
}
export type SeriesEntry = OkSeries | FailedSeries;

export type OverallEntry = ({ status: "ok" } & Scores) | { status: "failed" };

export interface BenchmarkData {
  targets: string[];
  models: string[];
  unit: string;
  intervalAlpha: number;
  horizonDays: number;
  series: Record<string, Record<string, SeriesEntry>>;
  overall: Record<string, Record<string, OverallEntry>>;
  bySeason: Record<string, Record<string, Partial<Record<Season, Scores>>>>;
  coverage: Record<string, Record<string, number>>;
}

type Rec = Record<string, unknown>;
const isRec = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);
const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const numArray = (v: unknown): v is number[] => Array.isArray(v) && v.every(isNum);

function rec(file: string, v: unknown, what: string): Rec {
  if (!isRec(v)) throw new DataLoadError(file, `${what} must be an object`);
  return v;
}

function scores(file: string, v: unknown, what: string): Scores {
  const r = rec(file, v, what);
  if (!isNum(r.rmse) || !isNum(r.mae) || !isNum(r.n)) {
    throw new DataLoadError(file, `${what} is missing rmse, mae or n`);
  }
  return { rmse: r.rmse, mae: r.mae, n: r.n };
}

/** Validate the two data files and reshape them for the view. */
export function buildBenchmark(forecasts: ForecastsData, metrics: MetricsData): BenchmarkData {
  const F = "forecasts.json";
  const M = "metrics.json";
  const splits = rec(F, forecasts.splits, "splits");
  const unit = typeof splits.unit === "string" ? splits.unit : "";
  if (!isNum(splits.interval_alpha) || !isNum(splits.horizon_days)) {
    throw new DataLoadError(F, "splits is missing interval_alpha or horizon_days");
  }
  const rawSeries = rec(F, forecasts.series, "series");
  const rawOverall = rec(M, metrics.overall, "overall");
  const rawSeason = rec(M, metrics.by_season, "by_season");
  const rawCov = rec(M, metrics.coverage, "coverage");

  const targets = Object.keys(rawSeries);
  if (targets.length === 0) throw new DataLoadError(F, "series has no targets");
  const models = Object.keys(rec(F, rawSeries[targets[0]], `series.${targets[0]}`));

  const series: BenchmarkData["series"] = {};
  const overall: BenchmarkData["overall"] = {};
  const bySeason: BenchmarkData["bySeason"] = {};
  const coverage: BenchmarkData["coverage"] = {};

  for (const t of targets) {
    series[t] = {};
    overall[t] = {};
    bySeason[t] = {};
    coverage[t] = {};
    const sT = rec(F, rawSeries[t], `series.${t}`);
    const oT = rec(M, rawOverall[t], `overall.${t}`);
    const bT = isRec(rawSeason[t]) ? (rawSeason[t] as Rec) : {};
    const cT = isRec(rawCov[t]) ? (rawCov[t] as Rec) : {};
    for (const m of models) {
      const s = rec(F, sT[m], `series.${t}.${m}`);
      if (s.status === "ok") {
        const { dates, actual, pred, lower, upper, residual } = s;
        const n = Array.isArray(dates) ? dates.length : -1;
        if (
          !Array.isArray(dates) || !dates.every((d) => typeof d === "string") ||
          !numArray(actual) || !numArray(pred) || !numArray(lower) ||
          !numArray(upper) || !numArray(residual) ||
          [actual, pred, lower, upper, residual].some((a) => a.length !== n)
        ) {
          throw new DataLoadError(F, `series.${t}.${m} has malformed arrays`);
        }
        series[t][m] = { status: "ok", dates, actual, pred, lower, upper, residual };
        const o = scores(M, oT[m], `overall.${t}.${m}`);
        overall[t][m] = { status: "ok", ...o };
        const seasons: Partial<Record<Season, Scores>> = {};
        const bM = isRec(bT[m]) ? (bT[m] as Rec) : {};
        for (const se of SEASON_ORDER) {
          if (bM[se] !== undefined) seasons[se] = scores(M, bM[se], `by_season.${t}.${m}.${se}`);
        }
        bySeason[t][m] = seasons;
        if (isNum(cT[m])) coverage[t][m] = cT[m];
      } else {
        series[t][m] = {
          status: "failed",
          message: typeof s.message === "string" ? s.message : "No details recorded",
        };
        overall[t][m] = { status: "failed" };
        bySeason[t][m] = {};
      }
    }
  }
  return {
    targets,
    models,
    unit,
    intervalAlpha: splits.interval_alpha,
    horizonDays: splits.horizon_days,
    series,
    overall,
    bySeason,
    coverage,
  };
}

const MODEL_LABELS: Record<string, string> = {
  seasonal_naive: "Seasonal naive",
  arima: "ARIMA",
  sarima: "SARIMA",
  prophet: "Prophet",
  lightgbm: "LightGBM",
};
const TARGET_LABELS: Record<string, string> = { total_renewables: "Total renewables" };

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");
export const modelLabel = (m: string) => MODEL_LABELS[m] ?? cap(m);
export const targetLabel = (t: string) => TARGET_LABELS[t] ?? cap(t);
export const fmt = (x: number) => x.toFixed(2);

export function mean(xs: readonly number[]): number {
  return xs.length === 0 ? Number.NaN : xs.reduce((a, b) => a + b, 0) / xs.length;
}
export function stdev(xs: readonly number[]): number {
  const m = mean(xs);
  return xs.length === 0 ? Number.NaN : Math.sqrt(mean(xs.map((x) => (x - m) ** 2)));
}
