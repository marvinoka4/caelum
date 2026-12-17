import type { Dated, Season } from "./types";

/** Calendar year of an ISO date string, or NaN if malformed. */
export function yearOf(date: string): number {
  return /^\d{4}/.test(date) ? Number(date.slice(0, 4)) : Number.NaN;
}

/** Meteorological season of an ISO date string, or null if malformed. */
export function seasonOf(date: string): Season | null {
  const m = /^\d{4}-(\d{2})/.exec(date);
  if (!m) return null;
  const month = Number(m[1]);
  if (month === 12 || month <= 2) return "winter";
  if (month >= 3 && month <= 5) return "spring";
  if (month >= 6 && month <= 8) return "summer";
  if (month >= 9 && month <= 11) return "autumn";
  return null;
}

/**
 * Keep rows whose year is in `years`, preserving order.
 * `null` means no year filter. An empty list keeps nothing.
 */
export function filterByYears<T extends Dated>(
  rows: readonly T[],
  years: readonly number[] | null,
): T[] {
  if (years === null) return [...rows];
  const wanted = new Set(years);
  return rows.filter((r) => wanted.has(yearOf(r.date)));
}

/**
 * Keep rows whose season equals `season`, preserving order.
 * `null` means no season filter.
 */
export function filterBySeason<T extends Dated>(
  rows: readonly T[],
  season: Season | null,
): T[] {
  if (season === null) return [...rows];
  return rows.filter((r) => seasonOf(r.date) === season);
}
