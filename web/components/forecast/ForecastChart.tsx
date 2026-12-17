"use client";
import {
  Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import ChartTooltip from "../ChartTooltip";
import { AXIS_TICK, COLORS, GRID_DASH } from "../theme";
import type { OkSeries } from "./model";

interface Props {
  series: OkSeries;
  unit: string;
  coveragePct: number;
  coverageObserved: number | null;
}

const HIDDEN = new Set(["base", "band"]);

export default function ForecastChart({ series, unit, coveragePct, coverageObserved }: Props) {
  const rows = series.dates.map((d, i) => ({
    date: d,
    actual: series.actual[i],
    pred: series.pred[i],
    base: series.lower[i],
    band: series.upper[i] - series.lower[i],
    lower: series.lower[i],
    upper: series.upper[i],
  }));
  return (
    <div>
      <p className="mb-5 max-w-3xl text-sm text-muted">
        Shaded band: {coveragePct}% prediction interval, values in {unit}.
        {coverageObserved !== null && ` Observed coverage: ${(coverageObserved * 100).toFixed(1)}%.`}
        {" "}Dates are the forecast days from each rolling origin, so gaps between windows are not drawn.
      </p>
      <div className="h-80 w-full" role="img" aria-label="Actual versus predicted values with prediction interval">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 16, right: 12, bottom: 8, left: 4 }}>
            <CartesianGrid stroke={COLORS.line} strokeDasharray={GRID_DASH} vertical={false} />
            <XAxis dataKey="date" minTickGap={56} tickMargin={10} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <YAxis width={44} axisLine={false} tickLine={false} tick={AXIS_TICK} />
            <Tooltip
              cursor={{ stroke: COLORS.line }}
              content={
                <ChartTooltip
                  format={(v, name, e) =>
                    HIDDEN.has(String(e.dataKey)) ? null : typeof v === "number" ? v.toFixed(2) : name
                  }
                  footer={(entries) => {
                    const p = entries[0]?.payload;
                    return p && typeof p.lower === "number" && typeof p.upper === "number"
                      ? `Interval ${p.lower.toFixed(2)} to ${p.upper.toFixed(2)}`
                      : null;
                  }}
                />
              }
            />
            <Legend iconType="circle" iconSize={8} wrapperStyle={{ paddingTop: 20, fontSize: 12, color: COLORS.muted }} />
            <Area dataKey="base" stackId="i" stroke="none" fill="transparent" legendType="none" isAnimationActive={false} name="base" />
            <Area dataKey="band" stackId="i" stroke="none" fill={COLORS.hydro} fillOpacity={0.14} name="Prediction interval" isAnimationActive={false} />
            <Line dataKey="actual" name="Actual" stroke={COLORS.ink} dot={false} strokeWidth={2.5} strokeLinecap="round" activeDot={{ r: 5, strokeWidth: 2, stroke: COLORS.canvas }} isAnimationActive={false} />
            <Line dataKey="pred" name="Predicted" stroke={COLORS.accent} dot={false} strokeWidth={2.5} strokeLinecap="round" activeDot={{ r: 5, strokeWidth: 2, stroke: COLORS.canvas }} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
