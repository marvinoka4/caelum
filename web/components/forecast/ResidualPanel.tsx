"use client";
import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import ChartTooltip from "../ChartTooltip";
import { AXIS_TICK, COLORS, GRID_DASH } from "../theme";
import { fmt, mean, stdev, type OkSeries } from "./model";

export default function ResidualPanel({ series, unit }: { series: OkSeries; unit: string }) {
  const rows = series.dates.map((d, i) => ({ date: d, residual: series.residual[i] }));
  return (
    <div>
      <dl className="mb-4 grid max-w-md grid-cols-2 gap-3">
        <div className="rounded-xl bg-surface p-3">
          <dt className="text-xs font-semibold text-muted">Mean residual</dt>
          <dd className="mt-0.5 text-lg font-extrabold tabular-nums">{fmt(mean(series.residual))} <span className="text-xs font-semibold text-muted">{unit}</span></dd>
        </div>
        <div className="rounded-xl bg-surface p-3">
          <dt className="text-xs font-semibold text-muted">Std dev</dt>
          <dd className="mt-0.5 text-lg font-extrabold tabular-nums">{fmt(stdev(series.residual))} <span className="text-xs font-semibold text-muted">{unit}</span></dd>
        </div>
      </dl>
      <p className="mb-5 max-w-3xl text-sm text-muted">
        Residual is actual minus predicted, in {unit}. Green bars above zero mean the model
        under-predicted. Magenta bars below zero mean it over-predicted.
      </p>
      <div className="h-64 w-full" role="img" aria-label="Residuals over the test period">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 16, right: 12, bottom: 8, left: 4 }}>
            <CartesianGrid stroke={COLORS.line} strokeDasharray={GRID_DASH} vertical={false} />
            <XAxis dataKey="date" minTickGap={56} tickMargin={10} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <YAxis width={44} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <Tooltip
              cursor={{ fill: COLORS.surface }}
              content={<ChartTooltip format={(v) => (typeof v === "number" ? v.toFixed(2) : "no data")} />}
            />
            <ReferenceLine y={0} stroke={COLORS.muted} strokeOpacity={0.5} />
            <Bar dataKey="residual" name="Residual" radius={[4, 4, 4, 4]} maxBarSize={10} isAnimationActive={false}>
              {rows.map((r) => (
                <Cell key={r.date} fill={r.residual >= 0 ? COLORS.positive : COLORS.accent} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
