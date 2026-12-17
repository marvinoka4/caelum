import { fmt, modelLabel, targetLabel, type BenchmarkData } from "./model";

interface Props {
  data: BenchmarkData;
  target: string;
  model: string;
  onSelect: (target: string, model: string) => void;
}

/** Models for one target, best RMSE first, failed fits last in their original order. */
function ranked(data: BenchmarkData, target: string): string[] {
  const rmse = (m: string): number | null => {
    const o = data.overall[target][m];
    return o.status === "ok" ? o.rmse : null;
  };
  return [...data.models].sort((a, b) => {
    const ra = rmse(a);
    const rb = rmse(b);
    if (ra === null && rb === null) return data.models.indexOf(a) - data.models.indexOf(b);
    if (ra === null) return 1;
    if (rb === null) return -1;
    return ra - rb;
  });
}

export default function Scorecard({ data, target, model, onSelect }: Props) {
  const order = ranked(data, target);
  const okRmses = order.flatMap((m) => {
    const o = data.overall[target][m];
    return o.status === "ok" ? [o.rmse] : [];
  });
  const best = okRmses.length ? Math.min(...okRmses) : null;

  return (
    <section aria-labelledby="scorecard-h" className="space-y-4">
      <div>
        <h2 id="scorecard-h" className="text-lg font-bold tracking-tight">
          Scorecard: {targetLabel(target)}
        </h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Test-period RMSE and MAE in {data.unit}. Lower is better. Models are ranked by RMSE.
          Select a card to plot that model.
        </p>
      </div>
      <ul className="space-y-3">
        {order.map((m, i) => {
          const o = data.overall[target][m];
          const s = data.series[target][m];
          const selected = m === model;
          const cov = data.coverage[target][m];
          const shell = `flex w-full items-center gap-4 rounded-xl border p-4 text-left transition-colors ${
            selected ? "border-accent bg-canvas shadow-card" : "border-transparent bg-surface hover:border-line hover:bg-canvas"
          }`;
          const badge = (
            <span
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gold text-sm font-extrabold tabular-nums text-ink"
            >
              {i + 1}
            </span>
          );
          if (o.status === "failed") {
            return (
              <li key={m}>
                <button
                  type="button"
                  onClick={() => onSelect(target, m)}
                  className={shell}
                  title={s.status === "failed" ? s.message : undefined}
                >
                  {badge}
                  <span className="min-w-0 flex-1">
                    <span className="block font-bold">{modelLabel(m)}</span>
                    <span className="block text-xs text-muted">No metrics recorded</span>
                  </span>
                  <span className="rounded-full bg-accent/10 px-3 py-1 text-xs font-bold text-accent">Failed</span>
                </button>
              </li>
            );
          }
          const isBest = o.rmse === best;
          return (
            <li key={m}>
              <button type="button" onClick={() => onSelect(target, m)} className={shell} aria-pressed={selected}>
                {badge}
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="font-bold">{modelLabel(m)}</span>
                    {isBest ? (
                      <span className="rounded-full bg-positive/15 px-2.5 py-0.5 text-[11px] font-bold text-positive-ink">
                        Best
                      </span>
                    ) : null}
                  </span>
                  <span className="block text-xs text-muted">
                    {cov === undefined
                      ? "No interval coverage recorded"
                      : `${(cov * 100).toFixed(1)}% interval coverage`}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  <span className={`block text-base font-extrabold tabular-nums ${isBest ? "text-positive-ink" : ""}`}>
                    RMSE {fmt(o.rmse)}
                  </span>
                  <span className="block text-sm font-bold tabular-nums text-muted">MAE {fmt(o.mae)}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
