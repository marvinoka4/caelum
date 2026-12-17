import { filterBySeason, filterByYears, seasonOf, yearOf } from "../../lib/filters";
import type { Season } from "../../lib/types";
import { COLORS } from "../theme";

export const SOURCES = ["wind", "solar", "hydro", "biomass"] as const;
export type Source = (typeof SOURCES)[number];

export const SOURCE_COLOURS: Record<Source | "demand" | "share", string> = {
  wind: COLORS.positive,
  solar: COLORS.gold,
  hydro: COLORS.hydro,
  biomass: COLORS.biomass,
  demand: COLORS.accent,
  share: COLORS.ink,
};

export const TRENDS_FILE = "trends.json";

export interface MonthRow {
  date: string;
  demand: number | null;
  wind: number | null;
  solar: number | null;
  hydro: number | null;
  biomass: number | null;
}

export interface ShareRow {
  date: string;
  share: number | null;
}

export interface SeasonStat {
  mean_gwh: number;
  n_days: number;
}

export interface OverviewData {
  months: MonthRow[];
  share: ShareRow[];
  annualShare: { year: number; share: number }[];
  seasonal: Record<string, Partial<Record<"winter" | "summer", SeasonStat>>>;
  shareDefinition: string;
}

export class OverviewLoadError extends Error {
  readonly file: string;
  constructor(file: string, detail: string) {
    super(`Could not load ${file}: ${detail}`);
    this.name = "OverviewLoadError";
    this.file = file;
  }
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj =>
  typeof v === "object" && v !== null && !Array.isArray(v);

function need(file: string, v: unknown, path: string): Obj {
  if (!isObj(v)) throw new OverviewLoadError(file, `"${path}" must be an object`);
  return v;
}

function numArray(file: string, v: unknown, path: string, len: number): (number | null)[] {
  if (!Array.isArray(v) || v.length !== len) {
    throw new OverviewLoadError(file, `"${path}" must be an array of length ${len}`);
  }
  return v.map((x) => (typeof x === "number" && Number.isFinite(x) ? x : null));
}

/** Validate trends.json and reshape the columnar monthly tables into rows. */
export function parseTrends(raw: unknown, file: string = TRENDS_FILE): OverviewData {
  const root = need(file, raw, "(top level)");
  const monthly = need(file, root.monthly, "monthly");
  const months = monthly.month;
  if (!Array.isArray(months) || !months.every((m) => typeof m === "string")) {
    throw new OverviewLoadError(file, `"monthly.month" must be an array of strings`);
  }
  const gwh = need(file, monthly.gwh, "monthly.gwh");
  const n = months.length;
  const cols = {} as Record<Source | "demand", (number | null)[]>;
  for (const k of [...SOURCES, "demand"] as const) {
    cols[k] = numArray(file, gwh[k], `monthly.gwh.${k}`, n);
  }
  const rows: MonthRow[] = (months as string[]).map((date, i) => ({
    date,
    demand: cols.demand[i],
    wind: cols.wind[i],
    solar: cols.solar[i],
    hydro: cols.hydro[i],
    biomass: cols.biomass[i],
  }));

  const rs = need(file, root.renewable_share, "renewable_share");
  const rsm = need(file, rs.monthly, "renewable_share.monthly");
  const sm = rsm.month;
  if (!Array.isArray(sm) || !sm.every((m) => typeof m === "string")) {
    throw new OverviewLoadError(file, `"renewable_share.monthly.month" must be an array of strings`);
  }
  const sv = numArray(file, rsm.share, "renewable_share.monthly.share", sm.length);
  const share: ShareRow[] = (sm as string[]).map((date, i) => ({ date, share: sv[i] }));
  const annual = need(file, rs.annual, "renewable_share.annual");
  const annualShare = Object.entries(annual)
    .filter((e): e is [string, number] => typeof e[1] === "number")
    .map(([y, s]) => ({ year: Number(y), share: s }))
    .sort((a, b) => a.year - b.year);

  const seasonalRaw = need(file, root.seasonal, "seasonal");
  const seasonal: OverviewData["seasonal"] = {};
  for (const [src, v] of Object.entries(seasonalRaw)) {
    if (!isObj(v)) continue;
    const entry: OverviewData["seasonal"][string] = {};
    for (const s of ["winter", "summer"] as const) {
      const st = v[s];
      if (isObj(st) && typeof st.mean_gwh === "number" && typeof st.n_days === "number") {
        entry[s] = { mean_gwh: st.mean_gwh, n_days: st.n_days };
      }
    }
    seasonal[src] = entry;
  }
  return {
    months: rows,
    share,
    annualShare,
    seasonal,
    shareDefinition: typeof rs.definition === "string" ? rs.definition : "",
  };
}

export async function loadOverview(): Promise<OverviewData> {
  let res: Response;
  try {
    res = await fetch(`/data/${TRENDS_FILE}`);
  } catch (e) {
    throw new OverviewLoadError(TRENDS_FILE, e instanceof Error ? e.message : "network error");
  }
  if (!res.ok) throw new OverviewLoadError(TRENDS_FILE, `HTTP ${res.status}`);
  let raw: unknown;
  try {
    raw = await res.json();
  } catch {
    throw new OverviewLoadError(TRENDS_FILE, "invalid JSON");
  }
  return parseTrends(raw);
}

export interface Filters {
  years: number[] | null;
  season: Season | null;
}

export function applyFilters<T extends { date: string }>(rows: readonly T[], f: Filters): T[] {
  return filterBySeason(filterByYears(rows, f.years), f.season);
}

export function availableYears(rows: readonly { date: string }[]): number[] {
  const set = new Set<number>();
  for (const r of rows) {
    const y = yearOf(r.date);
    if (!Number.isNaN(y)) set.add(y);
  }
  return [...set].sort((a, b) => a - b);
}

export interface SeasonCompareRow {
  source: Source | "demand";
  winter: number | null;
  summer: number | null;
}

/** Mean monthly GWh in winter and summer months of the selected years. */
export function seasonCompare(months: readonly MonthRow[], years: number[] | null): SeasonCompareRow[] {
  const sel = filterByYears(months, years);
  const mean = (key: Source | "demand", season: Season): number | null => {
    const vals = sel
      .filter((r) => seasonOf(r.date) === season)
      .map((r) => r[key])
      .filter((v): v is number => v !== null);
    return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
  };
  return ([...SOURCES, "demand"] as const).map((source) => ({
    source,
    winter: mean(source, "winter"),
    summer: mean(source, "summer"),
  }));
}
