export function ErrorNotice({ file, detail }: { file: string; detail?: string }) {
  return (
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-4 text-sm text-red-800">
      <p className="font-semibold">Could not load {file}</p>
      {detail ? <p className="mt-1">{detail}</p> : null}
    </div>
  );
}
