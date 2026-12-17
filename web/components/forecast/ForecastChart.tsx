"use client";
import {
  Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { OkSeries } from "./model";

interface Props {
  series: OkSeries;
  unit: string;
  coveragePct: number;
  coverageObserved: number | null;
}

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
      <p className="mb-2 text-sm text-slate-600">
        Shaded band: {coveragePct}% prediction interval.
        {coverageObserved !== null && ` Observed coverage: ${(coverageObserved * 100).toFixed(1)}%.`}
        {" "}Dates are the forecast days from each rolling origin, so gaps between windows are not drawn.
      </p>
      <div className="h-80 w-full" role="img" aria-label="Actual versus predicted values with prediction interval">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" minTickGap={48} tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} label={{ value: unit, angle: -90, position: "insideLeft", fontSize: 11 }} />
            <Tooltip
              formatter={(v, name) =>
                name === "base" || name === "band" ? null : [Number(v).toFixed(2), String(name)]
              }
            />
            <Legend />
            <Area dataKey="base" stackId="i" stroke="none" fill="transparent" legendType="none" isAnimationActive={false} name="base" />
            <Area dataKey="band" stackId="i" stroke="none" fill="#38bdf8" fillOpacity={0.25} name="Prediction interval" isAnimationActive={false} />
            <Line dataKey="actual" name="Actual" stroke="#0f172a" dot={false} strokeWidth={2} isAnimationActive={false} />
            <Line dataKey="pred" name="Predicted" stroke="#e11d48" dot={false} strokeWidth={2} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
