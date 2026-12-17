export type Season = "winter" | "spring" | "summer" | "autumn";

export const SEASONS: readonly Season[] = ["winter", "spring", "summer", "autumn"];

/** Any row that carries an ISO date string starting with YYYY-MM. */
export interface Dated {
  date: string;
}

export type JsonObject = Record<string, unknown>;

export interface SummaryData {
  date_range: JsonObject;
  series: unknown;
  headline_findings: unknown[];
}

export interface TrendsData {
  annual_gwh: JsonObject;
  excluded_years: unknown;
  renewable_share: JsonObject;
  seasonal: JsonObject;
  anomalies: unknown[];
  wind_2021: JsonObject;
  monthly: {
    month: string[];
    gwh: Record<string, number[]>;
    mw_mean: Record<string, number[]>;
  };
}

export interface CorrelationsData {
  pearson_vs_demand: JsonObject;
  n_obs: unknown;
}

export interface ForecastsData {
  splits: JsonObject;
  origins: unknown[];
  series: JsonObject;
}

export interface MetricsData {
  overall: JsonObject;
  by_season: JsonObject;
  coverage: JsonObject;
  failures: unknown;
}

export interface MethodologyData {
  [key: string]: unknown;
}

export interface DataFileMap {
  "summary.json": SummaryData;
  "trends.json": TrendsData;
  "correlations.json": CorrelationsData;
  "forecasts.json": ForecastsData;
  "metrics.json": MetricsData;
  "methodology.json": MethodologyData;
}

export type DataFileName = keyof DataFileMap;
