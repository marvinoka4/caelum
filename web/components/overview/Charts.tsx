"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  SOURCES,
  SOURCE_COLOURS,
  type MonthRow,
  type SeasonCompareRow,
  type ShareRow,
  type Source,
} from "./model";

const fmtGwh = (v: unknown) => (typeof v === "number" ? `${v.toFixed(0)} GWh` : "no data");
const fmtPct = (v: unknown) => (typeof v === "number" ? `${(v * 100).toFixed(1)}%` : "no data");

function Empty() {
  return <p className="py-10 text-center text-sm text-slate-500">No data for the current filters.</p>;
}

export function GenerationVsDemand({
  rows,
  visible,
}: {
  rows: MonthRow[];
  visible: ReadonlySet<Source>;
}) {
  if (rows.length === 0) return <Empty />;
  return (
    <div className="h-80" role="img" aria-label="Monthly generation by source against demand">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="date" minTickGap={40} />
          <YAxis yAxisId="gen" width={60} label={{ value: "Generation GWh", angle: -90, position: "insideLeft" }} />
          <YAxis
            yAxisId="dem"
            orientation="right"
            width={60}
            label={{ value: "Demand GWh", angle: 90, position: "insideRight" }}
          />
          <Tooltip formatter={fmtGwh} />
          <Legend />
          {SOURCES.filter((s) => visible.has(s)).map((s) => (
            <Line
              key={s}
              yAxisId="gen"
              dataKey={s}
              name={s}
              stroke={SOURCE_COLOURS[s]}
              dot={false}
              strokeWidth={2}
              isAnimationActive={false}
            />
          ))}
          <Line
            yAxisId="dem"
            dataKey="demand"
            name="demand"
            stroke={SOURCE_COLOURS.demand}
            strokeDasharray="5 3"
            dot={false}
            strokeWidth={2}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ShareChart({ rows }: { rows: ShareRow[] }) {
  if (rows.length === 0) return <Empty />;
  return (
    <div className="h-64" role="img" aria-label="Renewable share of demand by month">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="date" minTickGap={40} />
          <YAxis width={60} tickFormatter={(v: number) => fmtPct(v)} />
          <Tooltip formatter={fmtPct} />
          <Line
            dataKey="share"
            name="Renewable share"
            stroke={SOURCE_COLOURS.share}
            dot={false}
            strokeWidth={2}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function AnnualShareChart({ rows }: { rows: { year: number; share: number }[] }) {
  if (rows.length === 0) return <Empty />;
  return (
    <div className="h-56" role="img" aria-label="Annual renewable share of demand">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="year" />
          <YAxis width={60} tickFormatter={(v: number) => fmtPct(v)} />
          <Tooltip formatter={fmtPct} />
          <Bar dataKey="share" name="Annual share" fill={SOURCE_COLOURS.share} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SeasonPanelChart({ rows }: { rows: SeasonCompareRow[] }) {
  return (
    <div className="h-72" role="img" aria-label="Winter versus summer mean monthly generation">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="source" />
          <YAxis width={60} label={{ value: "Mean monthly GWh", angle: -90, position: "insideLeft" }} />
          <Tooltip formatter={fmtGwh} />
          <Legend />
          <Bar dataKey="winter" name="Winter" fill="#1e3a8a" isAnimationActive={false} />
          <Bar dataKey="summer" name="Summer" fill="#f97316" isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
