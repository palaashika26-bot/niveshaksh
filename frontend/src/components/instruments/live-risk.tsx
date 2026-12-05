"use client";

import { useState, type FormEvent } from "react";
import { AnalysisReference, ApiJobFeedback } from "@/components/shared/api-job-feedback";
import { Button, Card, CardContent, CardHeader, CardTitle, Input, Select } from "@/components/ui";
import { jsonBody } from "@/lib/api-client";
import { formatDate, formatNumber, formatPercent } from "@/lib/format";
import { stocks } from "@/lib/instruments";
import { useApiJob } from "@/lib/use-api-job";
import { useApiRead } from "@/lib/use-api-read";
import type { JobStatus, Limitation } from "@/types";

type RiskResult = {
  status: JobStatus;
  analysis_id: string;
  period?: { start: string; end: string; n_returns: number };
  metrics?: Record<string, number | null>;
  limitations?: Limitation[];
};

type Anomaly = { anomaly_id: number; date: string; test: string; classification: string; explanation: string | null };

export function AnomalyList({ symbol }: { symbol: string }) {
  const { data, error, loading, retry } = useApiRead<{ count: number; items: Anomaly[] }>(
    `/api/v1/anomalies?symbol=${encodeURIComponent(symbol)}&limit=10`
  );
  return (
    <Card>
      <CardHeader><CardTitle>Historical anomaly flags</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <ApiJobFeedback pending={loading} error={error} />
        {error && <Button onClick={retry} variant="outline">Retry</Button>}
        {data && (
          <>
            <p>{data.items.length ? `Showing ${data.items.length} of ${data.count} flags.` : "No anomaly flags in this window."}</p>
            <ul className="space-y-2 text-muted">
              {data.items.map((item) => (
                <li key={item.anomaly_id}>{formatDate(item.date)} · {item.test.replaceAll("_", " ")} · {item.classification.replaceAll("_", " ")}{item.explanation ? ` · ${item.explanation}` : ""}</li>
              ))}
            </ul>
            <p className="text-muted">Unexplained flags indicate gaps in the collected event data.</p>
          </>
        )}
      </CardContent>
    </Card>
  );
}

export function LiveRisk() {
  const job = useApiJob<RiskResult>("/api/v1/risk/analyze");
  const [symbol, setSymbol] = useState("TCS.NS");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void job.submit(jsonBody({
      instrument_symbol: symbol,
      from: fields.get("from"),
      to: fields.get("to"),
    }));
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader><CardTitle>Analyse a historical period</CardTitle></CardHeader>
        <CardContent className="space-y-5">
          <form onSubmit={submit} className="grid gap-4 sm:grid-cols-3">
            <label className="space-y-1 text-sm">Stock<Select value={symbol} onChange={(event) => setSymbol(event.target.value)}>{stocks.map((stock) => <option key={stock.symbol} value={stock.symbol}>{stock.name}</option>)}</Select></label>
            <label className="space-y-1 text-sm">From<Input name="from" type="date" defaultValue="2025-11-26" required /></label>
            <label className="space-y-1 text-sm">To<Input name="to" type="date" defaultValue="2026-11-26" required /></label>
            <Button type="submit" disabled={job.pending}>Analyse risk</Button>
          </form>
          <ApiJobFeedback pending={job.pending} error={job.error} />
          {job.result && (
            <section className="space-y-3" aria-live="polite">
              {job.result.period && <p className="text-sm">{formatDate(job.result.period.start)} – {formatDate(job.result.period.end)} · {job.result.period.n_returns} daily returns</p>}
              <dl className="grid gap-3 sm:grid-cols-3">
                {([["total_return", "Total return"], ["ann_volatility", "Annualised volatility"], ["max_drawdown", "Maximum drawdown"], ["benchmark_return", "Benchmark return"], ["sharpe", "Sharpe ratio"]] as const).map(([key, label]) => {
                  const value = job.result?.metrics?.[key];
                  return value === undefined ? null : <div key={key}><dt className="text-sm text-muted">{label}</dt><dd className="font-semibold">{key === "sharpe" ? formatNumber(value) : formatPercent(value, 2)}</dd></div>;
                })}
              </dl>
              {job.result.limitations?.map((item) => <p className="text-sm text-muted" key={item.id}>{item.text}</p>)}
              <AnalysisReference id={job.result.analysis_id} />
            </section>
          )}
        </CardContent>
      </Card>
      <AnomalyList symbol={symbol} />
    </div>
  );
}
