import type {
  CorrelationsData,
  DataFileMap,
  DataFileName,
  ForecastsData,
  MethodologyData,
  MetricsData,
  SummaryData,
  TrendsData,
} from "./types";

/** Raised when a data file fails to load or has an unexpected shape. */
export class DataLoadError extends Error {
  readonly file: string;

  constructor(file: string, detail: string) {
    super(`Could not load ${file}: ${detail}`);
    this.name = "DataLoadError";
    this.file = file;
  }
}

type Kind = "object" | "array" | "any";
type Spec = Record<string, Kind>;

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function check(file: string, raw: unknown, spec: Spec): void {
  if (!isObject(raw)) throw new DataLoadError(file, "top level is not an object");
  for (const [key, kind] of Object.entries(spec)) {
    if (!(key in raw)) throw new DataLoadError(file, `missing key "${key}"`);
    const v = raw[key];
    if (kind === "object" && !isObject(v)) {
      throw new DataLoadError(file, `key "${key}" must be an object`);
    }
    if (kind === "array" && !Array.isArray(v)) {
      throw new DataLoadError(file, `key "${key}" must be an array`);
    }
  }
}

const SPECS: Record<DataFileName, Spec> = {
  "summary.json": { date_range: "object", series: "any", headline_findings: "array" },
  "trends.json": {
    annual_gwh: "object",
    excluded_years: "any",
    renewable_share: "object",
    seasonal: "object",
    anomalies: "array",
    wind_2021: "object",
    monthly: "object",
  },
  "correlations.json": { pearson_vs_demand: "object", n_obs: "any" },
  "forecasts.json": { splits: "object", origins: "array", series: "object" },
  "metrics.json": {
    overall: "object",
    by_season: "object",
    coverage: "object",
    failures: "any",
  },
  "methodology.json": {},
};

async function loadJson<K extends DataFileName>(file: K): Promise<DataFileMap[K]> {
  let res: Response;
  try {
    res = await fetch(`/data/${file}`);
  } catch (e) {
    throw new DataLoadError(file, e instanceof Error ? e.message : "network error");
  }
  if (!res.ok) throw new DataLoadError(file, `HTTP ${res.status}`);
  let raw: unknown;
  try {
    raw = await res.json();
  } catch {
    throw new DataLoadError(file, "invalid JSON");
  }
  check(file, raw, SPECS[file]);
  return raw as DataFileMap[K];
}

export const loadSummary = (): Promise<SummaryData> => loadJson("summary.json");
export const loadTrends = (): Promise<TrendsData> => loadJson("trends.json");
export const loadCorrelations = (): Promise<CorrelationsData> => loadJson("correlations.json");
export const loadForecasts = (): Promise<ForecastsData> => loadJson("forecasts.json");
export const loadMetrics = (): Promise<MetricsData> => loadJson("metrics.json");
export const loadMethodology = (): Promise<MethodologyData> => loadJson("methodology.json");
