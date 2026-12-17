import type { ReactNode } from "react";

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl bg-surface p-5 sm:p-7">
      <h2 className="text-lg font-bold tracking-tight">{title}</h2>
      <div className="mt-3 space-y-4 text-sm leading-relaxed text-ink/80">{children}</div>
    </section>
  );
}

/** Large figure with a quiet label underneath. */
export function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-xl bg-canvas p-4">
      <p className="text-2xl font-extrabold tabular-nums text-ink">{value}</p>
      <p className="mt-0.5 text-xs font-semibold text-muted">{label}</p>
    </div>
  );
}
