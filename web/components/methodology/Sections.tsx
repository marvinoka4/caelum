import type { MethodologyData, MetricsData } from "../../lib/types";
import { Section, Stat } from "./Section";
import { arr, bestModels, datasets, failureCount, fmt, label, num, obj, splitSpans, str } from "./model";

export const REPO_URL = "https://github.com/marvinoka4/caelum";

const SPLIT_TONE: Record<string, string> = {
  train: "bg-ink",
  validation: "bg-gold",
  test: "bg-accent",
};

export function Provenance({ m }: { m: MethodologyData }) {
  const sets = datasets(m);
  return (
    <Section title="Data provenance">
      <p>
        The analysis combines national generation by fuel type and national demand for Great
        Britain, then aggregates both to daily and monthly datasets. Checksums let you confirm
        you are looking at the same inputs.
      </p>
      <ul className="grid gap-3 md:grid-cols-2">
        {sets.map((d) => (
          <li key={d.label} className="rounded-xl bg-canvas p-4">
            <p className="font-bold text-ink">{d.label}</p>
            <p className="mt-1 text-muted tabular-nums">
              {fmt(d.rows)} rows
              {d.interval ? `, ${d.interval} resolution` : ""}
              {d.first_date && d.last_date ? `, ${d.first_date} to ${d.last_date}` : ""}
            </p>
            <p className="mt-2 break-all font-mono text-xs text-muted">SHA-256 {d.sha256}</p>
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
    <Section title="Cleaning audit">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {Object.entries(dups).map(([k, v]) => (
          <Stat key={k} value={fmt(num(v))} label={`Duplicates removed, ${label(k)}`} />
        ))}
        <Stat value={fmt(num(c.min_day_coverage))} label="Minimum day coverage" />
        <Stat value={fmt(num(c.max_impute_gap_days))} label="Longest gap filled, days" />
      </div>
      <p>
        Timestamps are converted to UTC. Duplicate timestamps keep the {str(c.duplicate_rule)}{" "}
        record. A day is kept only when enough of its readings are present, and short gaps are
        filled by interpolation.
      </p>
      <p>
        Outliers are flagged, not removed, using an interquartile range rule (multiplier{" "}
        {fmt(num(th.iqr_k))}) and a z-score rule (threshold {fmt(num(th.zscore))}).
      </p>
      <div className="overflow-x-auto rounded-xl bg-canvas p-2">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="text-muted">
              <th className="px-3 py-2 font-semibold">Series</th>
              <th className="px-3 font-semibold">First valid day</th>
              <th className="px-3 font-semibold">Imputed days</th>
              <th className="px-3 font-semibold">IQR flags</th>
              <th className="px-3 font-semibold">Z-score flags</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(imputed).map(([k, v]) => {
              const f = obj(flags[k]);
              return (
                <tr key={k} className="border-t border-line">
                  <td className="px-3 py-2.5 font-semibold capitalize text-ink">{label(k)}</td>
                  <td className="px-3 tabular-nums">{str(obj(c.first_valid)[k]) ?? "n/a"}</td>
                  <td className="px-3 tabular-nums">{fmt(num(v))}</td>
                  <td className="px-3 tabular-nums">{fmt(num(f.iqr))}</td>
                  <td className="px-3 tabular-nums">{fmt(num(f.zscore))}</td>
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
  const spans = splitSpans(m);
  return (
    <Section title="Split strategy and evaluation">
      {spans.length > 0 ? (
        <div>
          <ol className="flex h-3 gap-1" aria-label="Chronological split timeline">
            {spans.map((p) => (
              <li
                key={p.key}
                className={`rounded-full ${SPLIT_TONE[p.key]}`}
                style={{ flexGrow: p.fraction, flexBasis: 0 }}
                title={`${p.label} until ${p.end}`}
              />
            ))}
          </ol>
          <ul className="mt-3 grid grid-cols-3 gap-3 text-xs">
            {spans.map((p) => (
              <li key={p.key}>
                <p className="flex items-center gap-1.5 font-bold text-ink">
                  <span aria-hidden="true" className={`inline-block h-2 w-2 rounded-full ${SPLIT_TONE[p.key]}`} />
                  {p.label}
                </p>
                <p className="text-muted tabular-nums">until {p.end}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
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
    <Section title="Verified findings">
      <p>
        For each target, the model with the lowest overall RMSE across all test windows is shown
        below. Lower is better.
      </p>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {best.map((b) => (
          <li key={b.target} className="rounded-xl bg-canvas p-4">
            <p className="text-xs font-semibold capitalize text-muted">{label(b.target)}</p>
            <p className="mt-1 flex items-center gap-2 font-bold capitalize text-ink">
              {label(b.model)}
              <span className="rounded-full bg-positive/15 px-2 py-0.5 text-[11px] font-bold normal-case text-positive-ink">
                Best
              </span>
            </p>
            <p className="mt-3 flex gap-5 tabular-nums">
              <span>
                <span className="block text-xl font-extrabold text-ink">{fmt(b.rmse)}</span>
                <span className="text-xs font-semibold text-muted">RMSE</span>
              </span>
              <span>
                <span className="block text-xl font-extrabold text-ink">{fmt(b.mae)}</span>
                <span className="text-xs font-semibold text-muted">MAE</span>
              </span>
            </p>
          </li>
        ))}
      </ul>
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
      <p className="rounded-xl bg-canvas p-4 font-mono text-xs leading-relaxed text-muted">
        {libs.map(([k, v]) => `${k} ${String(v)}`).join(", ")}
      </p>
      <p>
        Source code and run instructions:{" "}
        <a className="font-semibold text-accent underline underline-offset-2" href={REPO_URL} rel="noopener noreferrer">
          {REPO_URL}
        </a>
      </p>
      <a
        href={REPO_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-2 rounded-full bg-accent px-6 py-3 text-sm font-bold text-canvas shadow-card transition-opacity hover:opacity-90"
      >
        View the code on GitHub
        <span aria-hidden="true">{"\u2192"}</span>
      </a>
    </Section>
  );
}

export function Attribution({ m }: { m: MethodologyData }) {
  const items = arr(m.attribution).filter((x): x is string => typeof x === "string");
  return (
    <Section title="Attribution">
      <p>This work builds on open data from:</p>
      <ul className="flex flex-wrap gap-2">
        {items.map((a) => (
          <li key={a} className="rounded-full bg-canvas px-4 py-2 text-xs font-semibold text-ink">
            {a}
          </li>
        ))}
      </ul>
    </Section>
  );
}
