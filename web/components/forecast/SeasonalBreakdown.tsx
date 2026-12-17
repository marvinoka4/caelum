"use client";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "../ChartTooltip";
import { AXIS_TICK, COLORS, GRID_DASH } from "../theme";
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
      <p className="mb-5 text-sm text-muted">Errors by season, in {unit}.</p>
      <div className="h-64 w-full" role="img" aria-label="RMSE and MAE by season">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 16, right: 12, bottom: 8, left: 4 }} barGap={4} barCategoryGap="30%">
            <CartesianGrid stroke={COLORS.line} strokeDasharray={GRID_DASH} vertical={false} />
            <XAxis dataKey="season" tickMargin={10} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <YAxis width={44} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <Tooltip
              cursor={{ fill: COLORS.surface, radius: 8 }}
              content={<ChartTooltip format={(v) => (typeof v === "number" ? v.toFixed(2) : "no data")} />}
            />
            <Legend iconType="circle" iconSize={8} wrapperStyle={{ paddingTop: 20, fontSize: 12, color: COLORS.muted }} />
            <Bar dataKey="rmse" name="RMSE" fill={COLORS.ink} radius={[8, 8, 8, 8]} maxBarSize={14} isAnimationActive={false} />
            <Bar dataKey="mae" name="MAE" fill={COLORS.gold} radius={[8, 8, 8, 8]} maxBarSize={14} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="mt-6 w-full text-sm">
        <thead>
          <tr className="text-left text-xs font-semibold uppercase tracking-wider text-muted">
            <th className="py-2 font-semibold">Season</th>
            <th className="font-semibold">RMSE</th>
            <th className="font-semibold">MAE</th>
            <th className="font-semibold">Days</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.season} className="border-t border-line">
              <td className="py-2.5 font-semibold capitalize">{r.season}</td>
              <td className="font-semibold tabular-nums">{fmt(r.rmse)}</td>
              <td className="font-semibold tabular-nums">{fmt(r.mae)}</td>
              <td className="tabular-nums text-muted">{r.n}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
