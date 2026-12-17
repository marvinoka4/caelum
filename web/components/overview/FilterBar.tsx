"use client";

import { SEASONS, type Season } from "../../lib/types";
import { SOURCES, SOURCE_COLOURS, type Source } from "./model";

interface Props {
  years: number[];
  selectedYears: number[] | null;
  onYears: (y: number[] | null) => void;
  season: Season | null;
  onSeason: (s: Season | null) => void;
  visible: ReadonlySet<Source>;
  onToggleSource: (s: Source) => void;
}

const labelCls = "mb-2 block text-xs font-semibold uppercase tracking-wider text-muted";
const selectCls =
  "appearance-none rounded-full bg-canvas py-1.5 pl-3 pr-7 text-sm font-semibold tabular-nums text-ink " +
  "border border-line bg-[length:10px] bg-[right_0.75rem_center] bg-no-repeat cursor-pointer";
const CHEVRON =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' fill='none' stroke='%237B8499' stroke-width='2' stroke-linecap='round'/></svg>\")";

export default function FilterBar(p: Props) {
  const first = p.years[0];
  const last = p.years[p.years.length - 1];
  const from = p.selectedYears && p.selectedYears.length ? Math.min(...p.selectedYears) : first;
  const to = p.selectedYears && p.selectedYears.length ? Math.max(...p.selectedYears) : last;

  const setRange = (lo: number, hi: number) => {
    const next = p.years.filter((y) => y >= lo && y <= hi);
    p.onYears(next.length === p.years.length ? null : next);
  };

  const tabs: { key: Season | null; label: string }[] = [
    { key: null, label: "All" },
    ...SEASONS.map((s) => ({ key: s as Season | null, label: s })),
  ];

  return (
    <div className="space-y-6">
      <div role="tablist" aria-label="Season" className="flex gap-6 overflow-x-auto border-b border-line">
        {tabs.map((t) => {
          const on = p.season === t.key;
          return (
            <button
              key={t.label}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => p.onSeason(t.key)}
              className={`relative -mb-px whitespace-nowrap pb-3 text-sm font-semibold capitalize transition-colors ${
                on ? "text-ink" : "text-muted hover:text-ink"
              }`}
            >
              {t.label}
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

      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <fieldset>
          <legend className={labelCls}>Sources</legend>
          <div className="flex flex-wrap gap-2">
            {SOURCES.map((s) => {
              const on = p.visible.has(s);
              return (
                <label
                  key={s}
                  className={`relative flex cursor-pointer items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm font-semibold capitalize transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent ${
                    on ? "border-ink bg-ink text-canvas" : "border-line bg-canvas text-muted hover:text-ink"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="sr-only"
                    checked={on}
                    onChange={() => p.onToggleSource(s)}
                  />
                  <span
                    aria-hidden="true"
                    className="inline-block h-2.5 w-2.5 rounded-full"
                    style={{ background: SOURCE_COLOURS[s] }}
                  />
                  {s}
                </label>
              );
            })}
          </div>
        </fieldset>

        <fieldset>
          <legend className={labelCls}>Year range</legend>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="From year"
              className={selectCls}
              style={{ backgroundImage: CHEVRON }}
              value={from}
              onChange={(e) => {
                const lo = Number(e.target.value);
                setRange(lo, Math.max(lo, to));
              }}
            >
              {p.years.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
            <span className="text-sm text-muted">to</span>
            <select
              aria-label="To year"
              className={selectCls}
              style={{ backgroundImage: CHEVRON }}
              value={to}
              onChange={(e) => {
                const hi = Number(e.target.value);
                setRange(Math.min(from, hi), hi);
              }}
            >
              {p.years.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => p.onYears(null)}
              disabled={p.selectedYears === null}
              className="rounded-full px-3 py-1.5 text-sm font-semibold text-accent transition-opacity disabled:pointer-events-none disabled:opacity-0"
            >
              Reset
            </button>
          </div>
        </fieldset>
      </div>
    </div>
  );
}
