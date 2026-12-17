"use client";
import { useEffect, useMemo, useState } from "react";
import { loadForecasts, loadMetrics } from "@/lib/data";
import ErrorNotice from "./ErrorNotice";
import ForecastChart from "./ForecastChart";
import ResidualPanel from "./ResidualPanel";
import Scorecard from "./Scorecard";
import SeasonalBreakdown from "./SeasonalBreakdown";
import { buildBenchmark, modelLabel, targetLabel, type BenchmarkData } from "./model";

type State =
  | { kind: "loading" }
  | { kind: "error"; error: unknown }
  | { kind: "ready"; data: BenchmarkData };

export default function ForecastView() {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [target, setTarget] = useState<string | null>(null);
  const [model, setModel] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    Promise.all([loadForecasts(), loadMetrics()])
      .then(([f, m]) => {
        if (live) setState({ kind: "ready", data: buildBenchmark(f, m) });
      })
      .catch((error: unknown) => {
        if (live) setState({ kind: "error", error });
      });
    return () => {
      live = false;
    };
  }, []);

  if (state.kind === "loading") return <p className="text-sm text-slate-600">Loading forecast data...</p>;
  if (state.kind === "error") return <ErrorNotice error={state.error} />;
  const data = state.data;
  const t = target ?? data.targets[0];
  const m = model ?? data.models[0];
  return <Loaded data={data} target={t} model={m} setTarget={setTarget} setModel={setModel} />;
}

interface LoadedProps {
  data: BenchmarkData;
  target: string;
  model: string;
  setTarget: (t: string) => void;
  setModel: (m: string) => void;
}

function Loaded({ data, target, model, setTarget, setModel }: LoadedProps) {
  const series = data.series[target][model];
  const seasons = data.bySeason[target][model];
  const coveragePct = useMemo(() => Math.round((1 - data.intervalAlpha) * 100), [data.intervalAlpha]);
  const cov = data.coverage[target][model] ?? null;
  const selectCls = "rounded border border-slate-300 bg-white px-2 py-1 text-sm";
  return (
    <div className="space-y-8">
      <Scorecard
        data={data}
        target={target}
        model={model}
        onSelect={(t, m) => {
          setTarget(t);
          setModel(m);
        }}
      />
      <section aria-labelledby="sel-h" className="space-y-4">
        <h2 id="sel-h" className="text-lg font-semibold">Model detail</h2>
        <div className="flex flex-wrap gap-4">
          <label className="text-sm">
            <span className="mr-2">Source</span>
            <select className={selectCls} value={target} onChange={(e) => setTarget(e.target.value)}>
              {data.targets.map((x) => <option key={x} value={x}>{targetLabel(x)}</option>)}
            </select>
          </label>
          <label className="text-sm">
            <span className="mr-2">Model</span>
            <select className={selectCls} value={model} onChange={(e) => setModel(e.target.value)}>
              {data.models.map((x) => <option key={x} value={x}>{modelLabel(x)}</option>)}
            </select>
          </label>
        </div>
        {series.status === "failed" ? (
          <div role="status" className="rounded border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            <p className="font-semibold">
              {modelLabel(model)} failed for {targetLabel(target)}.
            </p>
            <p>No metrics or forecasts were recorded. Reason: {series.message}</p>
          </div>
        ) : (
          <div className="space-y-8">
            <div>
              <h3 className="mb-2 font-medium">Actual versus predicted</h3>
              <ForecastChart series={series} unit={data.unit} coveragePct={coveragePct} coverageObserved={cov} />
            </div>
            <div>
              <h3 className="mb-2 font-medium">Residual diagnostics</h3>
              <ResidualPanel series={series} unit={data.unit} />
            </div>
            <div>
              <h3 className="mb-2 font-medium">Seasonal breakdown</h3>
              <SeasonalBreakdown seasons={seasons} unit={data.unit} />
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
