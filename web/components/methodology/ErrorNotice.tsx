export function ErrorNotice({ file, detail }: { file: string; detail?: string }) {
  return (
    <div role="alert" className="rounded-2xl border border-accent/30 bg-accent/5 p-5 text-sm text-ink">
      <p className="font-bold text-accent">Could not load {file}</p>
      {detail ? <p className="mt-1">{detail}</p> : null}
    </div>
  );
}
