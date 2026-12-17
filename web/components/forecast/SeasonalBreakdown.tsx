"use client";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt, SEASON_ORDER, type Scores, type Season } from "./model";

export default function SeasonalBreakdown({
  seasons, unit,
}: { seasons: Partial<Record<Season, Scores>>; unit: string }) {
  const rows = SEASON_ORDER.flatMap((s) => {
    const v = seasons[s];
    return v ? [{ season: s, rmse: v.rmse, mae: v.mae, n: v.n }] : [];
  });
  return (
    <div>
      <div className="h-64 w-full" role="img" aria-label="RMSE and MAE by season">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="season" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} label={{ value: unit, angle: -90, position: "insideLeft", fontSize: 11 }} />
            <Tooltip formatter={(v) => Number(v).toFixed(2)} />
            <Legend />
            <Bar dataKey="rmse" name="RMSE" fill="#0ea5e9" isAnimationActive={false} />
            <Bar dataKey="mae" name="MAE" fill="#f59e0b" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="mt-2 w-full text-sm">
        <thead><tr className="text-left text-slate-500"><th className="py-1">Season</th><th>RMSE</th><th>MAE</th><th>Days</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.season} className="border-t border-slate-100">
              <td className="py-1 capitalize">{r.season}</td><td>{fmt(r.rmse)}</td><td>{fmt(r.mae)}</td><td>{r.n}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
