"use client";

import { useEffect, useState } from "react";
import { ErrorNotice } from "../../components/methodology/ErrorNotice";
import {
  Attribution,
  Cleaning,
  Findings,
  Provenance,
  Reproducibility,
  Split,
} from "../../components/methodology/Sections";
import { DataLoadError, loadMethodology, loadMetrics } from "../../lib/data";
import type { MethodologyData, MetricsData } from "../../lib/types";

interface State {
  methodology?: MethodologyData;
  metrics?: MetricsData;
  errors: { file: string; detail: string }[];
  done: boolean;
}

function toError(file: string, e: unknown): { file: string; detail: string } {
  if (e instanceof DataLoadError) return { file: e.file, detail: e.message };
  return { file, detail: e instanceof Error ? e.message : "unknown error" };
}

export default function MethodologyPage() {
  const [s, setS] = useState<State>({ errors: [], done: false });

  useEffect(() => {
    let live = true;
    Promise.allSettled([loadMethodology(), loadMetrics()]).then(([m, k]) => {
      if (!live) return;
      const errors: State["errors"] = [];
      if (m.status === "rejected") errors.push(toError("methodology.json", m.reason));
      if (k.status === "rejected") errors.push(toError("metrics.json", k.reason));
      setS({
        methodology: m.status === "fulfilled" ? m.value : undefined,
        metrics: k.status === "fulfilled" ? k.value : undefined,
        errors,
        done: true,
      });
    });
    return () => {
      live = false;
    };
  }, []);

  return (
    <article>
      <h1 className="text-2xl font-semibold">Methodology and Reproducibility</h1>
      <p className="mt-2 text-sm text-slate-600">
        Where the data comes from, how it was cleaned, how models were tested and what was found.
      </p>
      {!s.done ? <p className="mt-6 text-sm text-slate-500">Loading</p> : null}
      <div className="mt-4 space-y-3">
        {s.errors.map((e) => (
          <ErrorNotice key={e.file} file={e.file} detail={e.detail} />
        ))}
      </div>
      {s.methodology ? (
        <>
          <Provenance m={s.methodology} />
          <Cleaning m={s.methodology} />
          <Split m={s.methodology} />
        </>
      ) : null}
      {s.metrics ? <Findings metrics={s.metrics} /> : null}
      {s.methodology ? (
        <>
          <Reproducibility m={s.methodology} />
          <Attribution m={s.methodology} />
        </>
      ) : null}
    </article>
  );
}
