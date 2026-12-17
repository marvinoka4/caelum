"use client";
import {
  Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmt, mean, stdev, type OkSeries } from "./model";

export default function ResidualPanel({ series, unit }: { series: OkSeries; unit: string }) {
  const rows = series.dates.map((d, i) => ({ date: d, residual: series.residual[i] }));
  return (
    <div>
      <dl className="mb-2 flex flex-wrap gap-x-6 text-sm text-slate-700">
        <div><dt className="inline text-slate-500">Mean residual: </dt><dd className="inline">{fmt(mean(series.residual))} {unit}</dd></div>
        <div><dt className="inline text-slate-500">Std dev: </dt><dd className="inline">{fmt(stdev(series.residual))} {unit}</dd></div>
      </dl>
      <p className="mb-2 text-sm text-slate-600">Residual is actual minus predicted. Bars above zero mean the model under-predicted.</p>
      <div className="h-64 w-full" role="img" aria-label="Residuals over the test period">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" minTickGap={48} tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} label={{ value: unit, angle: -90, position: "insideLeft", fontSize: 11 }} />
            <Tooltip formatter={(v) => Number(v).toFixed(2)} />
            <ReferenceLine y={0} stroke="#475569" />
            <Bar dataKey="residual" name="Residual" fill="#6366f1" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
