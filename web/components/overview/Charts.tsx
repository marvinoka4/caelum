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
import ChartTooltip from "../ChartTooltip";
import { AXIS_TICK, COLORS, GRID_DASH } from "../theme";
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

const MARGIN = { top: 16, right: 12, bottom: 8, left: 4 };
const LEGEND_STYLE = { paddingTop: 20, fontSize: 12, color: COLORS.muted };
const grid = <CartesianGrid stroke={COLORS.line} strokeDasharray={GRID_DASH} vertical={false} />;
const axisProps = { axisLine: false, tickLine: false, tick: AXIS_TICK } as const;
const tooltipWith = (format: (v: unknown) => string) => (
  <Tooltip
    cursor={{ stroke: COLORS.line }}
    content={<ChartTooltip format={(v) => format(v)} />}
  />
);
const barTooltipWith = (format: (v: unknown) => string) => (
  <Tooltip
    cursor={{ fill: COLORS.surface, radius: 8 }}
    content={<ChartTooltip format={(v) => format(v)} />}
  />
);

function Empty() {
  return <p className="rounded-xl bg-surface py-10 text-center text-sm text-muted">No data for the current filters.</p>;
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
        <LineChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="date" minTickGap={48} tickMargin={10} {...axisProps} />
          <YAxis yAxisId="gen" width={52} {...axisProps} />
          <YAxis yAxisId="dem" orientation="right" width={52} {...axisProps} />
          {tooltipWith(fmtGwh)}
          <Legend iconType="circle" iconSize={8} wrapperStyle={LEGEND_STYLE} />
          {SOURCES.filter((s) => visible.has(s)).map((s) => (
            <Line
              key={s}
              yAxisId="gen"
              dataKey={s}
              name={s}
              stroke={SOURCE_COLOURS[s]}
              dot={false}
              strokeWidth={2.5}
              strokeLinecap="round"
              activeDot={{ r: 5, strokeWidth: 2, stroke: COLORS.canvas }}
              isAnimationActive={false}
            />
          ))}
          <Line
            yAxisId="dem"
            dataKey="demand"
            name="demand"
            stroke={SOURCE_COLOURS.demand}
            strokeDasharray="6 4"
            dot={false}
            strokeWidth={2}
            strokeLinecap="round"
            activeDot={{ r: 5, strokeWidth: 2, stroke: COLORS.canvas }}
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
        <LineChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="date" minTickGap={48} tickMargin={10} {...axisProps} />
          <YAxis width={52} tickFormatter={(v: number) => fmtPct(v)} {...axisProps} />
          {tooltipWith(fmtPct)}
          <Line
            dataKey="share"
            name="Renewable share"
            stroke={SOURCE_COLOURS.share}
            dot={false}
            strokeWidth={2.5}
            strokeLinecap="round"
            activeDot={{ r: 5, strokeWidth: 2, stroke: COLORS.canvas }}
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
        <BarChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="year" tickMargin={10} {...axisProps} />
          <YAxis width={52} tickFormatter={(v: number) => fmtPct(v)} {...axisProps} />
          {barTooltipWith(fmtPct)}
          <Bar
            dataKey="share"
            name="Annual share"
            fill={SOURCE_COLOURS.share}
            radius={[8, 8, 8, 8]}
            maxBarSize={16}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SeasonPanelChart({ rows }: { rows: SeasonCompareRow[] }) {
  return (
    <div className="h-72" role="img" aria-label="Winter versus summer mean monthly generation">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={MARGIN} barGap={4} barCategoryGap="30%">
          {grid}
          <XAxis dataKey="source" tickMargin={10} {...axisProps} />
          <YAxis width={52} {...axisProps} />
          {barTooltipWith(fmtGwh)}
          <Legend iconType="circle" iconSize={8} wrapperStyle={LEGEND_STYLE} />
          <Bar dataKey="winter" name="Winter" fill={COLORS.positive} radius={[8, 8, 8, 8]} maxBarSize={14} isAnimationActive={false} />
          <Bar dataKey="summer" name="Summer" fill={COLORS.accent} radius={[8, 8, 8, 8]} maxBarSize={14} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
