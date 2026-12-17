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

  if (state.kind === "loading") {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-10 w-2/3 animate-pulse rounded-xl bg-surface" />
        <div className="h-64 animate-pulse rounded-2xl bg-surface" />
        <p className="sr-only">Loading forecast data</p>
      </div>
    );
  }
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

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-canvas p-5 shadow-card sm:p-7">
      <h3 className="mb-5 text-base font-bold tracking-tight">{title}</h3>
      {children}
    </section>
  );
}

function Loaded({ data, target, model, setTarget, setModel }: LoadedProps) {
  const series = data.series[target][model];
  const seasons = data.bySeason[target][model];
  const coveragePct = useMemo(() => Math.round((1 - data.intervalAlpha) * 100), [data.intervalAlpha]);
  const cov = data.coverage[target][model] ?? null;
  return (
    <div className="space-y-8">
      <div role="tablist" aria-label="Target series" className="flex gap-6 overflow-x-auto border-b border-line">
        {data.targets.map((x) => {
          const on = x === target;
          return (
            <button
              key={x}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => setTarget(x)}
              className={`relative -mb-px whitespace-nowrap pb-3 text-sm font-semibold transition-colors ${
                on ? "text-ink" : "text-muted hover:text-ink"
              }`}
            >
              {targetLabel(x)}
              <span
                aria-hidden="true"
                className={`absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-accent transition-opacity ${
                  on ? "opacity-100" : "opacity-0"
                }`}
              />
            </button>
          );
        })}
      </div>

      <Scorecard
        data={data}
        target={target}
        model={model}
        onSelect={(t, m) => {
          setTarget(t);
          setModel(m);
        }}
      />

      <section aria-labelledby="sel-h" className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 id="sel-h" className="text-lg font-bold tracking-tight">Model detail</h2>
          <div role="group" aria-label="Active model" className="flex flex-wrap gap-2">
            {data.models.map((x) => {
              const on = x === model;
              return (
                <button
                  key={x}
                  type="button"
                  aria-pressed={on}
                  onClick={() => setModel(x)}
                  className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition-colors ${
                    on
                      ? "border-accent bg-accent text-canvas"
                      : "border-line bg-canvas text-muted hover:text-ink"
                  }`}
                >
                  {modelLabel(x)}
                </button>
              );
            })}
          </div>
        </div>
        {series.status === "failed" ? (
          <div role="status" className="rounded-2xl border border-accent/30 bg-accent/5 p-5 text-sm text-ink">
            <p className="font-bold text-accent">
              {modelLabel(model)} failed for {targetLabel(target)}.
            </p>
            <p className="mt-1 text-muted">No metrics or forecasts were recorded. Reason: {series.message}</p>
          </div>
        ) : (
          <div className="space-y-6">
            <Panel title="Actual versus predicted">
              <ForecastChart series={series} unit={data.unit} coveragePct={coveragePct} coverageObserved={cov} />
            </Panel>
            <Panel title="Residual diagnostics">
              <ResidualPanel series={series} unit={data.unit} />
            </Panel>
            <Panel title="Seasonal breakdown">
              <SeasonalBreakdown seasons={seasons} unit={data.unit} />
            </Panel>
          </div>
        )}
      </section>
    </div>
  );
}
