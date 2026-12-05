"use client";

import { MarketsExplorer } from "@/components/markets/markets-explorer";
import { Button } from "@/components/ui";
import type { Instrument } from "@/lib/instruments";
import { useApiRead } from "@/lib/use-api-read";

export function LiveMarkets() {
  const stocks = useApiRead<{ items: { symbol: string; name: string; bars: number }[] }>("/api/v1/instruments?type=stock&limit=100");
  const funds = useApiRead<{ items: { fund_id: string; name: string; category: string; nav_points: number }[] }>("/api/v1/funds?limit=100");
  const error = stocks.error ?? funds.error;
  if (error) {
    return <div className="space-y-3"><p role="alert" className="text-sm text-muted">{error}</p><Button variant="outline" onClick={() => { stocks.retry(); funds.retry(); }}>Retry</Button></div>;
  }
  if (!stocks.data || !funds.data) return <p role="status" className="text-sm text-muted">Loading stock and fund coverage…</p>;
  const instruments: Instrument[] = [
    ...stocks.data.items.map((row) => ({
      kind: "stock" as const, symbol: row.symbol, name: row.name, category: "NSE-listed equity",
      availability: `${row.bars} trading days`,
    })),
    ...funds.data.items.map((row) => ({
      kind: "fund" as const, code: row.fund_id, name: row.name, category: row.category,
      availability: `${row.nav_points} NAV observations`,
    })),
  ];
  return <MarketsExplorer instruments={instruments} />;
}
