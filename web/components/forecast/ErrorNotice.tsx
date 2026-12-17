import { DataLoadError } from "@/lib/data";

export default function ErrorNotice({ error }: { error: unknown }) {
  const file = error instanceof DataLoadError ? error.file : null;
  const message = error instanceof Error ? error.message : "Unknown error";
  return (
    <div role="alert" className="rounded-2xl border border-accent/30 bg-accent/5 p-5 text-sm text-ink">
      <p className="font-bold text-accent">{file ? `Data problem in ${file}` : "Data problem"}</p>
      <p>{message}</p>
    </div>
  );
}
