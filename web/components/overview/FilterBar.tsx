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

const chip = (on: boolean) =>
  `rounded border px-2 py-1 text-xs ${
    on ? "border-slate-800 bg-slate-800 text-white" : "border-slate-300 bg-white text-slate-700"
  }`;

export default function FilterBar(p: Props) {
  const toggleYear = (y: number) => {
    const cur = p.selectedYears ?? p.years;
    const next = cur.includes(y) ? cur.filter((v) => v !== y) : [...cur, y].sort((a, b) => a - b);
    p.onYears(next.length === p.years.length ? null : next);
  };
  return (
    <div className="space-y-3 rounded border border-slate-200 bg-white p-4">
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Sources</legend>
        <div className="flex flex-wrap gap-3">
          {SOURCES.map((s) => (
            <label key={s} className="flex items-center gap-1 text-sm capitalize">
              <input
                type="checkbox"
                checked={p.visible.has(s)}
                onChange={() => p.onToggleSource(s)}
              />
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ background: SOURCE_COLOURS[s] }}
              />
              {s}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Season</legend>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={chip(p.season === null)} onClick={() => p.onSeason(null)}>
            All
          </button>
          {SEASONS.map((s) => (
            <button
              key={s}
              type="button"
              className={`${chip(p.season === s)} capitalize`}
              onClick={() => p.onSeason(s)}
            >
              {s}
            </button>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Years</legend>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={chip(p.selectedYears === null)} onClick={() => p.onYears(null)}>
            All
          </button>
          {p.years.map((y) => (
            <button
              key={y}
              type="button"
              className={chip(p.selectedYears !== null && p.selectedYears.includes(y))}
              onClick={() => toggleYear(y)}
            >
              {y}
            </button>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
