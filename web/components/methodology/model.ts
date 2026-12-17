import type { MethodologyData, MetricsData } from "../../lib/types";

type Obj = Record<string, unknown>;

export interface Dataset {
  label: string;
  rows: number;
  sha256: string;
  interval?: string;
  first_date?: string;
  last_date?: string;
}

export interface Best {
  target: string;
  model: string;
  rmse: number;
  mae: number;
}

export function obj(v: unknown): Obj {
  return typeof v === "object" && v !== null && !Array.isArray(v) ? (v as Obj) : {};
}
export function arr(v: unknown): unknown[] {
  return Array.isArray(v) ? v : [];
}
export function num(v: unknown): number | undefined {
  return typeof v === "number" ? v : undefined;
}
export function str(v: unknown): string | undefined {
  return typeof v === "string" ? v : undefined;
}

export const fmt = (n: number | undefined): string =>
  n === undefined ? "n/a" : n.toLocaleString("en-GB");

export const label = (key: string): string => key.replace(/_/g, " ");

export function datasets(m: MethodologyData): Dataset[] {
  return Object.values(obj(m.datasets)).map((d) => {
    const o = obj(d);
    return {
      label: str(o.label) ?? "Dataset",
      rows: num(o.rows) ?? 0,
      sha256: str(o.sha256) ?? "",
      interval: str(o.interval),
      first_date: str(o.first_date),
      last_date: str(o.last_date),
    };
  });
}

/** Best model per target by lowest overall RMSE, skipping failed fits. */
export function bestModels(metrics: MetricsData): Best[] {
  const out: Best[] = [];
  for (const [target, models] of Object.entries(metrics.overall)) {
    let best: Best | undefined;
    for (const [model, r] of Object.entries(obj(models))) {
      const o = obj(r);
      const rmse = num(o.rmse);
      const mae = num(o.mae);
      if (o.status !== "ok" || rmse === undefined || mae === undefined) continue;
      if (!best || rmse < best.rmse) best = { target, model, rmse, mae };
    }
    if (best) out.push(best);
  }
  return out;
}

export interface SplitSpan {
  key: "train" | "validation" | "test";
  label: string;
  end: string;
  /** Share of the full timeline, between 0 and 1. */
  fraction: number;
}

const MS_PER_DAY = 86_400_000;

/**
 * Chronological split segments. Widths follow the calendar when the first
 * dataset date is known, and fall back to equal thirds otherwise.
 */
export function splitSpans(m: MethodologyData): SplitSpan[] {
  const s = obj(m.splits);
  const ends = [str(s.train_end), str(s.val_end), str(s.test_end)];
  if (ends.some((e) => e === undefined)) return [];
  const [trainEnd, valEnd, testEnd] = ends as string[];
  const starts = datasets(m)
    .map((d) => d.first_date)
    .filter((d): d is string => d !== undefined)
    .sort();
  const t = (d: string) => Date.parse(d);
  const bounds = [starts[0] === undefined ? Number.NaN : t(starts[0]), t(trainEnd), t(valEnd), t(testEnd)];
  const days = [1, 2, 3].map((i) => (bounds[i] - bounds[i - 1]) / MS_PER_DAY);
  const total = days.reduce((a, b) => a + b, 0);
  const usable = days.every((d) => Number.isFinite(d) && d > 0) && total > 0;
  const frac = (i: number) => (usable ? days[i] / total : 1 / 3);
  return [
    { key: "train", label: "Train", end: trainEnd, fraction: frac(0) },
    { key: "validation", label: "Validation", end: valEnd, fraction: frac(1) },
    { key: "test", label: "Test", end: testEnd, fraction: frac(2) },
  ];
}

export function failureCount(metrics: MetricsData): number {
  return arr(metrics.failures).length;
}
