export function ApiJobFeedback({ pending, error }: { pending: boolean; error?: string }) {
  return (
    <>
      {pending && <p role="status" className="text-sm text-muted">Waiting for the analysis to complete…</p>}
      {error && <p role="alert" className="rounded-md border border-danger-200 bg-danger-50 p-3 text-sm text-danger-700">{error}</p>}
    </>
  );
}

export function AnalysisReference({ id }: { id: string }) {
  return <p className="break-all text-xs text-muted">Report analysis ID <code>{id}</code></p>;
}
