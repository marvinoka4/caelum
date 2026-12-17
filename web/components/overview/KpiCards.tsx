import type { Kpi } from "./kpis";

function Delta({ kpi, lead }: { kpi: Kpi; lead: boolean }) {
  if (!kpi.delta || !kpi.trend) return null;
  const arrow = kpi.trend === "up" ? "\u25B2" : kpi.trend === "down" ? "\u25BC" : "\u25CF";
  const tone = lead
    ? "bg-ink/10 text-ink"
    : kpi.trend === "up"
      ? "bg-positive/15 text-positive-ink"
      : kpi.trend === "down"
        ? "bg-accent/10 text-accent"
        : "bg-line text-muted";
  return (
    <span className={`mt-3 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold tabular-nums ${tone}`}>
      <span aria-hidden="true" className="text-[8px]">{arrow}</span>
      {kpi.delta}
    </span>
  );
}

export function KpiCards({ kpis }: { kpis: Kpi[] }) {
  if (kpis.length === 0) return null;
  return (
    <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Key figures">
      {kpis.map((k, i) => {
        const lead = i === 0;
        return (
          <li
            key={k.id}
            className={`flex flex-col items-start rounded-2xl p-5 ${
              lead ? "bg-gold text-ink shadow-card" : "bg-surface text-ink"
            }`}
          >
            <p className="text-3xl font-extrabold tracking-tight tabular-nums sm:text-[2rem]">{k.value}</p>
            <p className={`mt-1 text-sm font-semibold ${lead ? "text-ink/80" : "text-muted"}`}>{k.label}</p>
            <p className={`text-xs ${lead ? "text-ink/60" : "text-muted"}`}>{k.caption}</p>
            <Delta kpi={k} lead={lead} />
          </li>
        );
      })}
    </ul>
  );
}

export function KpiSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-hidden="true">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="h-32 animate-pulse rounded-2xl bg-surface" />
      ))}
    </div>
  );
}
