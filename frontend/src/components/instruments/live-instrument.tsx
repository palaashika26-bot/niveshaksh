"use client";

import { ApiJobFeedback } from "@/components/shared/api-job-feedback";
import { Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui";
import { formatDate, formatNumber, formatPercent } from "@/lib/format";
import { useApiRead } from "@/lib/use-api-read";
import type { Limitation } from "@/types";

type History = { series: { date: string; close?: number; nav?: number; tr_index?: number | null }[]; count: number };
type Metrics = { metrics: Record<string, { value: number | null; unit: string; note?: string }>; limitations: Limitation[] };
type Detail = { price_basis: string; benchmark_symbol: string | null; source: { name: string } | null; data_quality_issues: string[] };

function StockSource({ symbol }: { symbol: string }) {
  const { data, error, loading, retry } = useApiRead<Detail>(`/api/v1/instruments/${symbol}`);
  return (
    <div className="space-y-2">
      <ApiJobFeedback pending={loading} error={error} />
      {error && <Button variant="outline" onClick={retry}>Retry source</Button>}
      {data && <p className="text-sm text-muted">{[data.price_basis, data.source?.name, data.benchmark_symbol].filter(Boolean).join(" · ")}</p>}
      {data?.data_quality_issues.map((issue) => <p className="text-sm text-muted" key={issue}>{issue}</p>)}
    </div>
  );
}

export function LiveInstrument({ kind, id }: { kind: "stock" | "fund"; id: string }) {
  const symbol = encodeURIComponent(id);
  const stock = kind === "stock";
  const prefix = stock ? `/api/v1/market/${symbol}` : `/api/v1/funds/${symbol}`;
  const history = useApiRead<History>(`${prefix}/${stock ? "history?fields=ohlcv,tr_index&limit=366" : "nav?limit=366"}`);
  const metrics = useApiRead<Metrics>(`${prefix}/metrics`);
  const rows = history.data?.series.slice(-12).reverse() ?? [];
  return (
    <>
      <Card>
        <CardHeader><CardTitle>{stock ? "Historical daily close" : "Historical NAV"}</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <ApiJobFeedback pending={history.loading} error={history.error} />
          {history.error && <Button variant="outline" onClick={history.retry}>Retry history</Button>}
          {history.data && (
            <>
              <p className="text-sm text-muted">{rows.length ? `Showing ${rows.length} of ${history.data.count} observations.` : "No observations in this window."}</p>
              {rows.length > 0 && <table className="w-full text-sm">
                <thead><tr className="border-b border-border text-left"><th scope="col">Date</th><th scope="col">{stock ? "Close (INR)" : "NAV (INR)"}</th>{stock && <th scope="col">Total-return index</th>}</tr></thead>
                <tbody>{rows.map((row) => <tr className="border-b border-border" key={row.date}><td className="py-1">{formatDate(row.date)}</td><td>{formatNumber(stock ? row.close : row.nav)}</td>{stock && <td>{formatNumber(row.tr_index)}</td>}</tr>)}</tbody>
              </table>}
            </>
          )}
          {stock && <StockSource symbol={symbol} />}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Historical performance and risk</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <ApiJobFeedback pending={metrics.loading} error={metrics.error} />
          {metrics.error && <Button variant="outline" onClick={metrics.retry}>Retry metrics</Button>}
          {metrics.data && (
            <>
              <dl className="grid gap-4 sm:grid-cols-3">
                {Object.entries(metrics.data.metrics).map(([key, metric]) => (
                  <div key={key}>
                    <dt className="text-sm capitalize text-muted">{key.replaceAll("_", " ")}</dt>
                    <dd className="font-semibold">{metric.unit === "ratio" && !/sharpe|sortino|beta|correlation/.test(key) ? formatPercent(metric.value, 2) : formatNumber(metric.value)}</dd>
                    {metric.note && <dd className="text-xs text-muted">{metric.note}</dd>}
                  </div>
                ))}
              </dl>
              {metrics.data.limitations.map((item) => <p key={item.id} className="text-sm text-muted">{item.text}</p>)}
            </>
          )}
        </CardContent>
      </Card>
    </>
  );
}
