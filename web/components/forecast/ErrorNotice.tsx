import { DataLoadError } from "@/lib/data";

export default function ErrorNotice({ error }: { error: unknown }) {
  const file = error instanceof DataLoadError ? error.file : null;
  const message = error instanceof Error ? error.message : "Unknown error";
  return (
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-4 text-sm text-red-800">
      <p className="font-semibold">{file ? `Data problem in ${file}` : "Data problem"}</p>
      <p>{message}</p>
    </div>
  );
}
