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

export function failureCount(metrics: MetricsData): number {
  return arr(metrics.failures).length;
}
