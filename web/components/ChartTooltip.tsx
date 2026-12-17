"use client";

import { COLORS } from "./theme";

interface Entry {
  name?: unknown;
  value?: unknown;
  color?: string;
  dataKey?: unknown;
  payload?: Record<string, unknown>;
}

interface Props {
  active?: boolean;
  payload?: readonly Entry[];
  label?: unknown;
  /** Format a value for display. Return null to hide the row. */
  format?: (value: unknown, name: string, entry: Entry) => string | null;
  /** Optional extra line rendered under the rows. */
  footer?: (entries: readonly Entry[]) => string | null;
}

/** White rounded tooltip with a soft shadow, shared by every chart. */
export default function ChartTooltip({ active, payload, label, format, footer }: Props) {
  if (!active || !payload || payload.length === 0) return null;
  const rows = payload.flatMap((e) => {
    const name = String(e.name ?? e.dataKey ?? "");
    const text = format
      ? format(e.value, name, e)
      : typeof e.value === "number"
        ? e.value.toFixed(2)
        : String(e.value ?? "");
    return text === null ? [] : [{ name, text, color: e.color ?? COLORS.ink }];
  });
  const extra = footer ? footer(payload) : null;
  return (
    <div className="min-w-36 rounded-xl border border-line bg-canvas px-3 py-2.5 text-xs shadow-tooltip">
      {label !== undefined && label !== null && label !== "" ? (
        <p className="mb-1.5 font-semibold text-ink">{String(label)}</p>
      ) : null}
      <ul className="space-y-1">
        {rows.map((r) => (
          <li key={r.name} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-muted">
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: r.color }} />
              <span className="capitalize">{r.name}</span>
            </span>
            <span className="font-semibold tabular-nums text-ink">{r.text}</span>
          </li>
        ))}
      </ul>
      {extra ? <p className="mt-1.5 border-t border-line pt-1.5 text-muted tabular-nums">{extra}</p> : null}
    </div>
  );
}
