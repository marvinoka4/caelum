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
    <article className="space-y-6">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight">Methodology and Reproducibility</h1>
        <p className="mt-2 max-w-2xl text-muted">
          Where the data comes from, how it was cleaned, how models were tested and what was found.
        </p>
      </header>
      {!s.done ? (
        <div className="space-y-4" aria-busy="true">
          <div className="h-40 animate-pulse rounded-2xl bg-surface" />
          <div className="h-40 animate-pulse rounded-2xl bg-surface" />
          <p className="sr-only">Loading</p>
        </div>
      ) : null}
      {s.errors.length > 0 ? (
        <div className="space-y-3">
          {s.errors.map((e) => (
            <ErrorNotice key={e.file} file={e.file} detail={e.detail} />
          ))}
        </div>
      ) : null}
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
