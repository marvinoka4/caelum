import { describe, expect, it } from "vitest";
import * as fc from "fast-check";
import { filterBySeason, filterByYears, seasonOf, yearOf } from "./filters";
import { SEASONS } from "./types";

// Feature: v1, Property 22: Web filters return exactly the matching rows
// **Validates: Requirements 11.2, 11.3**

const rowArb = fc
  .record({
    y: fc.integer({ min: 2015, max: 2026 }),
    m: fc.integer({ min: 1, max: 12 }),
    d: fc.integer({ min: 1, max: 28 }),
    id: fc.nat(),
  })
  .map(({ y, m, d, id }) => ({
    date: `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`,
    id,
  }));
const rowsArb = fc.array(rowArb, { maxLength: 60 });
const yearsArb = fc.array(fc.integer({ min: 2014, max: 2027 }), { maxLength: 8 });
const seasonArb = fc.constantFrom(...SEASONS);
const opts = { numRuns: 100 };

describe("Property 22: Web filters return exactly the matching rows", () => {
  it("filterByYears keeps exactly the rows with a selected year, in order", () => {
    fc.assert(
      fc.property(rowsArb, yearsArb, (rows, years) => {
        const set = new Set(years);
        expect(filterByYears(rows, years)).toEqual(rows.filter((r) => set.has(yearOf(r.date))));
      }),
      opts,
    );
  });

  it("filterBySeason keeps exactly the rows in the season, in order", () => {
    fc.assert(
      fc.property(rowsArb, seasonArb, (rows, season) => {
        expect(filterBySeason(rows, season)).toEqual(rows.filter((r) => seasonOf(r.date) === season));
      }),
      opts,
    );
  });

  it("null filters keep every row", () => {
    fc.assert(
      fc.property(rowsArb, (rows) => {
        expect(filterByYears(rows, null)).toEqual(rows);
        expect(filterBySeason(rows, null)).toEqual(rows);
      }),
      opts,
    );
  });

  it("combining filters is order-independent", () => {
    fc.assert(
      fc.property(rowsArb, yearsArb, seasonArb, (rows, years, season) => {
        const a = filterBySeason(filterByYears(rows, years), season);
        const b = filterByYears(filterBySeason(rows, season), years);
        expect(a).toEqual(b);
      }),
      opts,
    );
  });
});
