"use client";

import { useEffect, useMemo, useState } from "react";
import type { Season } from "../../lib/types";
import { AnnualShareChart, GenerationVsDemand, SeasonPanelChart, ShareChart } from "./Charts";
import FilterBar from "./FilterBar";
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
    <section className="rounded border border-slate-200 bg-white p-4">
      <h2 className="text-lg font-semibold">{title}</h2>
      {note ? <p className="mb-2 text-sm text-slate-600">{note}</p> : null}
      {children}
    </section>
  );
}

export default function OverviewView() {
  const [data, setData] = useState<OverviewData | null>(null);
  const [error, setError] = useState<string | null>(null);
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
      <div role="alert" className="rounded border border-red-300 bg-red-50 p-4 text-sm text-red-800">
        {error}
      </div>
    );
  }
  if (!data) return <p className="text-sm text-slate-600">Loading data</p>;

  const toggleSource = (s: Source) =>
    setVisible((prev) => {
      const next = new Set(prev);
      if (next.has(s)) next.delete(s);
      else next.add(s);
      return next;
    });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Overview and trends</h1>
        <p className="mt-1 text-slate-600">
          Monthly UK renewable generation by source against demand.
        </p>
      </header>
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
        <h3 className="mt-4 text-sm font-medium">Annual share (complete years)</h3>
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
