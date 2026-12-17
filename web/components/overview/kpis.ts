import type { SummaryData, TrendsData } from "../../lib/types";

export interface Kpi {
  id: string;
  label: string;
  value: string;
  /** Short comparison line, for example change against the previous year. */
  delta: string | null;
  /** Direction of the change, used to colour the delta. */
  trend: "up" | "down" | "flat" | null;
  caption: string;
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

/** Sorted (year, value) pairs from an object keyed by year. */
function yearSeries(v: unknown): { year: number; value: number }[] {
  if (!isObj(v)) return [];
  return Object.entries(v)
    .filter((e): e is [string, number] => typeof e[1] === "number" && Number.isFinite(e[1]))
    .map(([y, value]) => ({ year: Number(y), value }))
    .filter((p) => Number.isFinite(p.year))
    .sort((a, b) => a.year - b.year);
}

const trendOf = (diff: number): Kpi["trend"] => (diff > 0 ? "up" : diff < 0 ? "down" : "flat");
const sign = (n: number) => (n > 0 ? "+" : "");
const group = (n: number) => Math.round(n).toLocaleString("en-GB");

function latestTwo(points: { year: number; value: number }[]) {
  const last = points[points.length - 1];
  const prev = points[points.length - 2];
  return last ? { last, prev } : null;
}

function percentChange(last: number, prev: number | undefined): { delta: string; trend: Kpi["trend"] } | null {
  if (prev === undefined || prev === 0) return null;
  const pct = ((last - prev) / Math.abs(prev)) * 100;
  return { delta: `${sign(pct)}${pct.toFixed(1)}% on prior year`, trend: trendOf(pct) };
}

/**
 * Build the KPI summary cards. Every figure is derived from the loaded files.
 * A card is skipped when its source data is missing, never filled with a guess.
 */
export function buildKpis(summary: SummaryData | null, trends: TrendsData): Kpi[] {
  const out: Kpi[] = [];

  const share = latestTwo(yearSeries((trends.renewable_share as Obj | undefined)?.annual));
  if (share) {
    const pts = share.prev ? (share.last.value - share.prev.value) * 100 : null;
    out.push({
      id: "share",
      label: "Renewable share of demand",
      value: `${(share.last.value * 100).toFixed(1)}%`,
      delta: pts === null ? null : `${sign(pts)}${pts.toFixed(1)} pts on prior year`,
      trend: pts === null ? null : trendOf(pts),
      caption: `Complete year ${share.last.year}`,
    });
  }

  const annual = isObj(trends.annual_gwh) ? trends.annual_gwh : {};
  for (const [id, key, label] of [
    ["total", "total_renewables", "Total renewable generation"],
    ["wind", "wind", "Wind generation"],
  ] as const) {
    const pair = latestTwo(yearSeries(annual[key]));
    if (!pair) continue;
    const change = percentChange(pair.last.value, pair.prev?.value);
    out.push({
      id,
      label,
      value: `${group(pair.last.value)} GWh`,
      delta: change?.delta ?? null,
      trend: change?.trend ?? null,
      caption: `Complete year ${pair.last.year}`,
    });
  }

  const range = summary?.date_range;
  if (isObj(range) && typeof range.n_days === "number") {
    const start = typeof range.start === "string" ? range.start : null;
    const end = typeof range.end === "string" ? range.end : null;
    out.push({
      id: "days",
      label: "Days of daily records",
      value: group(range.n_days),
      delta: null,
      trend: null,
      caption: start && end ? `${start} to ${end}` : "Full record",
    });
  }
  return out;
}
