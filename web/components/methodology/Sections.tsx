import type { MethodologyData, MetricsData } from "../../lib/types";
import { Section } from "./Section";
import { arr, bestModels, datasets, failureCount, fmt, label, num, obj, str } from "./model";

export const REPO_URL = "https://github.com/marvinoka4/caelum";

export function Provenance({ m }: { m: MethodologyData }) {
  const sets = datasets(m);
  return (
    <Section title="Data provenance">
      <p>
        The analysis combines national generation by fuel type and national demand for Great
        Britain, then aggregates both to daily and monthly datasets. Checksums let you confirm
        you are looking at the same inputs.
      </p>
      <ul className="space-y-2">
        {sets.map((d) => (
          <li key={d.label} className="rounded border border-slate-200 bg-white p-3">
            <p className="font-medium">{d.label}</p>
            <p>
              {fmt(d.rows)} rows
              {d.interval ? `, ${d.interval} resolution` : ""}
              {d.first_date && d.last_date ? `, ${d.first_date} to ${d.last_date}` : ""}
            </p>
            <p className="break-all font-mono text-xs text-slate-500">SHA-256 {d.sha256}</p>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function Cleaning({ m }: { m: MethodologyData }) {
  const c = obj(m.cleaning);
  const dups = obj(c.duplicates_removed);
  const imputed = obj(c.imputed_days);
  const flags = obj(c.outlier_flags);
  const th = obj(c.outlier_thresholds);
  return (
    <Section title="Cleaning">
      <p>
        Timestamps are converted to UTC. Duplicate timestamps keep the {str(c.duplicate_rule)}{" "}
        record; removed counts are{" "}
        {Object.entries(dups)
          .map(([k, v]) => `${fmt(num(v))} for ${label(k)}`)
          .join(" and ")}
        . A day is kept only when at least {fmt(num(c.min_day_coverage))} of its readings are
        present, and gaps of up to {fmt(num(c.max_impute_gap_days))} days are filled by
        interpolation.
      </p>
      <p>
        Outliers are flagged, not removed, using an interquartile range rule (multiplier{" "}
        {fmt(num(th.iqr_k))}) and a z-score rule (threshold {fmt(num(th.zscore))}).
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-300">
              <th className="py-1 pr-4">Series</th>
              <th className="pr-4">First valid day</th>
              <th className="pr-4">Imputed days</th>
              <th className="pr-4">IQR flags</th>
              <th>Z-score flags</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(imputed).map(([k, v]) => {
              const f = obj(flags[k]);
              return (
                <tr key={k} className="border-b border-slate-100">
                  <td className="py-1 pr-4 capitalize">{label(k)}</td>
                  <td className="pr-4">{str(obj(c.first_valid)[k]) ?? "n/a"}</td>
                  <td className="pr-4">{fmt(num(v))}</td>
                  <td className="pr-4">{fmt(num(f.iqr))}</td>
                  <td>{fmt(num(f.zscore))}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

export function Split({ m }: { m: MethodologyData }) {
  const s = obj(m.splits);
  const e = obj(m.evaluation);
  const names = arr(obj(m.models).names).filter((x): x is string => typeof x === "string");
  return (
    <Section title="Split strategy and evaluation">
      <p>
        Data up to {str(s.train_end)} is used for training, up to {str(s.val_end)} for
        validation and up to {str(s.test_end)} for testing. Models are scored with a rolling
        origin: every {fmt(num(e.origin_step_days))} days a forecast is made for the next{" "}
        {fmt(num(e.horizon_days))} days and compared with what happened. Errors are in{" "}
        {str(e.unit)}, using {arr(e.metrics).map((x) => String(x).toUpperCase()).join(" and ")}.
        Intervals target {fmt(num(e.interval_alpha))} miss rate. The seasonal period is{" "}
        {fmt(num(e.seasonal_period))} days and the random seed is {fmt(num(m.seed))}.
      </p>
      <p>Models compared: {names.map(label).join(", ")}.</p>
    </Section>
  );
}

export function Findings({ metrics }: { metrics: MetricsData }) {
  const best = bestModels(metrics);
  const failed = failureCount(metrics);
  return (
    <Section title="Findings">
      <p>
        For each target, the model with the lowest overall RMSE across all test windows is shown
        below. Lower is better.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-300">
              <th className="py-1 pr-4">Target</th>
              <th className="pr-4">Best model</th>
              <th className="pr-4">RMSE</th>
              <th>MAE</th>
            </tr>
          </thead>
          <tbody>
            {best.map((b) => (
              <tr key={b.target} className="border-b border-slate-100">
                <td className="py-1 pr-4 capitalize">{label(b.target)}</td>
                <td className="pr-4 capitalize">{label(b.model)}</td>
                <td className="pr-4">{fmt(b.rmse)}</td>
                <td>{fmt(b.mae)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {failed === 0
          ? "Every model fitted successfully on every target."
          : `${fmt(failed)} model fits failed and are marked in the benchmark view.`}
      </p>
    </Section>
  );
}

export function Reproducibility({ m }: { m: MethodologyData }) {
  const libs = Object.entries(obj(m.libraries));
  return (
    <Section title="Reproducibility">
      <p>
        Results are deterministic for a fixed seed and library set. Numbers are rounded to{" "}
        {fmt(num(m.precision))} decimal places. Pinned versions:
      </p>
      <p className="font-mono text-xs">{libs.map(([k, v]) => `${k} ${String(v)}`).join(", ")}</p>
      <p>
        Source code and run instructions:{" "}
        <a className="text-sky-700 underline" href={REPO_URL} rel="noopener noreferrer">
          {REPO_URL}
        </a>
      </p>
    </Section>
  );
}

export function Attribution({ m }: { m: MethodologyData }) {
  const items = arr(m.attribution).filter((x): x is string => typeof x === "string");
  return (
    <Section title="Attribution">
      <p>This work builds on open data from:</p>
      <ul className="list-disc pl-5">
        {items.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
    </Section>
  );
}
