import { describe, expect, it } from "vitest";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";

const WEB_ROOT = resolve(__dirname, "..");
const EXCLUDED_DIRS = new Set(["node_modules", ".next", "out", "tests", "public"]);
const SOURCE_EXT = /\.(ts|tsx|js|jsx|mjs|css)$/;

function collect(dir: string): string[] {
  const files: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) {
      if (!EXCLUDED_DIRS.has(name)) files.push(...collect(full));
    } else if (SOURCE_EXT.test(name) && !/\.test\.(ts|tsx)$/.test(name)) {
      files.push(full);
    }
  }
  return files;
}

const files = collect(WEB_ROOT).map((f) => ({
  path: relative(WEB_ROOT, f),
  text: readFileSync(f, "utf8"),
}));

function find(re: RegExp): string[] {
  const hits: string[] = [];
  for (const { path, text } of files) {
    text.split("\n").forEach((line, i) => {
      if (re.test(line)) hits.push(`${path}:${i + 1}: ${line.trim()}`);
    });
  }
  return hits;
}

describe("web static scan", () => {
  it("finds source files to scan", () => {
    expect(files.length).toBeGreaterThan(0);
  });

  it("makes no external fetches (Req 10.2)", () => {
    expect(find(/\bfetch\(\s*["'`]https?:\/\//)).toEqual([]);
    expect(find(/\b(axios|XMLHttpRequest|WebSocket|EventSource)\b/)).toEqual([]);
    // Every fetch call must target a same-origin /data path.
    const fetches = find(/\bfetch\(/).filter((l) => !/fetch\(\s*`\/data\//.test(l));
    expect(fetches).toEqual([]);
  });

  it("makes no Python backend calls (Req 10.3)", () => {
    expect(find(/child_process|\bspawn\(|\bexecSync\(/)).toEqual([]);
    expect(find(/\.py\b|\/api\/|localhost|127\.0\.0\.1|\b(flask|fastapi|uvicorn)\b/i)).toEqual([]);
  });

  it("contains no hard-coded numeric result literals (Req 13.3, 13.8)", () => {
    // Decimals or unit-bearing numbers inside strings or JSX text.
    expect(find(/["'`>]\s*-?\d+\.\d+/)).toEqual([]);
    expect(find(/\d\s?(GWh|MWh|TWh|MW|GW)(?![A-Za-z])/)).toEqual([]);
  });

  it(`never mentions ${"grid" + "watch"} in web source (Req 13.5)`, () => {
    expect(find(new RegExp("grid" + "watch", "i"))).toEqual([]);
  });

  it("uses no en or em dash characters (Req 15.2)", () => {
    expect(find(/[\u2013\u2014]/)).toEqual([]);
  });
});
