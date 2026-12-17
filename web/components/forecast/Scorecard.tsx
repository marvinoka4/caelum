import { fmt, modelLabel, targetLabel, type BenchmarkData } from "./model";

interface Props {
  data: BenchmarkData;
  target: string;
  model: string;
  onSelect: (target: string, model: string) => void;
}

export default function Scorecard({ data, target, model, onSelect }: Props) {
  return (
    <section aria-labelledby="scorecard-h" className="space-y-2">
      <h2 id="scorecard-h" className="text-lg font-semibold">Scorecard</h2>
      <p className="text-sm text-slate-600">
        Test-period RMSE and MAE in {data.unit}. Lower is better. The lowest RMSE per source is
        marked. Select a cell to plot that model and source.
      </p>
      <div className="overflow-x-auto rounded border border-slate-200 bg-white">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-left">
              <th scope="col" className="p-2">Source</th>
              {data.models.map((m) => (
                <th key={m} scope="col" className="p-2">{modelLabel(m)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.targets.map((t) => {
              const rmses = data.models.flatMap((m) => {
                const o = data.overall[t][m];
                return o.status === "ok" ? [o.rmse] : [];
              });
              const best = rmses.length ? Math.min(...rmses) : null;
              return (
                <tr key={t} className="border-b border-slate-100 last:border-0">
                  <th scope="row" className="p-2 text-left font-medium">{targetLabel(t)}</th>
                  {data.models.map((m) => {
                    const o = data.overall[t][m];
                    const s = data.series[t][m];
                    const selected = t === target && m === model;
                    const base = `p-2 align-top ${selected ? "bg-sky-50 outline outline-1 outline-sky-400" : ""}`;
                    if (o.status === "failed") {
                      return (
                        <td key={m} className={base}>
                          <button
                            type="button"
                            onClick={() => onSelect(t, m)}
                            className="text-left text-red-700"
                            title={s.status === "failed" ? s.message : undefined}
                          >
                            <span className="font-semibold">Failed</span>
                            <span className="block text-xs">No metrics recorded</span>
                          </button>
                        </td>
                      );
                    }
                    return (
                      <td key={m} className={base}>
                        <button
                          type="button"
                          onClick={() => onSelect(t, m)}
                          className="text-left"
                          aria-pressed={selected}
                        >
                          <span className={o.rmse === best ? "font-semibold text-emerald-700" : ""}>
                            RMSE {fmt(o.rmse)}{o.rmse === best ? " (best)" : ""}
                          </span>
                          <span className="block text-slate-600">MAE {fmt(o.mae)}</span>
                        </button>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
