"use client";

import { useEffect, useMemo, useState } from "react";
import { loadSummary, loadTrends } from "../../lib/data";
import type { Season } from "../../lib/types";
import { AnnualShareChart, GenerationVsDemand, SeasonPanelChart, ShareChart } from "./Charts";
import FilterBar from "./FilterBar";
import { KpiCards, KpiSkeleton } from "./KpiCards";
import { buildKpis, type Kpi } from "./kpis";
import {
  OverviewLoadError,
  SOURCES,
  applyFilters,
  availableYears,
  loadOverview,
  seasonCompare,
  type OverviewData,
  type Source,
} from "./model";

function Card({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-canvas p-5 shadow-card sm:p-7">
      <h2 className="text-lg font-bold tracking-tight">{title}</h2>
      {note ? <p className="mb-6 mt-1 max-w-2xl text-sm text-muted">{note}</p> : <div className="mb-6" />}
      {children}
    </section>
  );
}

export default function OverviewView() {
  const [data, setData] = useState<OverviewData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [kpis, setKpis] = useState<Kpi[] | null>(null);
  const [years, setYears] = useState<number[] | null>(null);
  const [season, setSeason] = useState<Season | null>(null);
  const [visible, setVisible] = useState<ReadonlySet<Source>>(new Set(SOURCES));

  useEffect(() => {
    let live = true;
    loadOverview().then(
      (d) => live && setData(d),
      (e: unknown) =>
        live &&
        setError(
          e instanceof OverviewLoadError
            ? e.message
            : e instanceof Error
              ? e.message
              : "Could not load trends.json: unknown error",
        ),
    );
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    let live = true;
    Promise.all([loadSummary().catch(() => null), loadTrends()]).then(
      ([summary, trends]) => live && setKpis(buildKpis(summary, trends)),
      () => live && setKpis([]),
    );
    return () => {
      live = false;
    };
  }, []);

  const filters = useMemo(() => ({ years, season }), [years, season]);
  const yearList = useMemo(() => (data ? availableYears(data.months) : []), [data]);
  const months = useMemo(() => (data ? applyFilters(data.months, filters) : []), [data, filters]);
  const share = useMemo(() => (data ? applyFilters(data.share, filters) : []), [data, filters]);
  const annual = useMemo(
    () => (data ? data.annualShare.filter((a) => years === null || years.includes(a.year)) : []),
    [data, years],
  );
  const compare = useMemo(() => (data ? seasonCompare(data.months, years) : []), [data, years]);

  if (error) {
    return (
      <div role="alert" className="rounded-2xl border border-accent/30 bg-accent/5 p-5 text-sm font-medium text-accent">
        {error}
      </div>
    );
  }
  if (!data) {
    return (
      <div className="space-y-8" aria-busy="true">
        <KpiSkeleton />
        <div className="h-96 animate-pulse rounded-2xl bg-surface" />
        <p className="sr-only">Loading data</p>
      </div>
    );
  }

  const toggleSource = (s: Source) =>
    setVisible((prev) => {
      const next = new Set(prev);
      if (next.has(s)) next.delete(s);
      else next.add(s);
      return next;
    });

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight">Overview and trends</h1>
        <p className="mt-2 text-muted">
          Monthly UK renewable generation by source against demand.
        </p>
      </header>
      {kpis === null ? <KpiSkeleton /> : <KpiCards kpis={kpis} />}
      <FilterBar
        years={yearList}
        selectedYears={years}
        onYears={setYears}
        season={season}
        onSeason={setSeason}
        visible={visible}
        onToggleSource={toggleSource}
      />
      <Card title="Generation against demand" note="Generation uses the left axis and demand the right axis.">
        <GenerationVsDemand rows={months} visible={visible} />
      </Card>
      <Card title="Renewable share of demand" note={data.shareDefinition}>
        <ShareChart rows={share} />
        <h3 className="mb-4 mt-8 text-sm font-bold">Annual share (complete years)</h3>
        <AnnualShareChart rows={annual} />
      </Card>
      <Card
        title="Winter versus summer"
        note="Mean monthly GWh in winter and summer months of the selected years. The season filter does not apply to this panel."
      >
        <SeasonPanelChart rows={compare} />
      </Card>
    </div>
  );
}
