import { ArrowLeft, LineChart } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import {
  DataSourcePanel,
  HistoricalChartPanel,
  InstrumentIdentity,
  MetricPanel,
  RiskAnomalyPanel,
} from "@/components/instruments";
import { formatDate } from "@/lib/format";
import {
  findStock,
  stockAssumptions,
  stockLimitations,
  stockMetrics,
  stocks,
} from "@/lib/instruments";
import { siteConfig } from "@/lib/site";

type StockPageProps = {
  params: Promise<{ symbol: string }>;
};

export function generateStaticParams() {
  return stocks.map((stock) => ({ symbol: stock.symbol }));
}

export async function generateMetadata({
  params,
}: StockPageProps): Promise<Metadata> {
  const { symbol } = await params;
  const stock = findStock(symbol);

  if (!stock) {
    notFound();
  }

  return {
    title: `${stock.name} (${stock.symbol})`,
    description: `Research preview for ${stock.name}: historical performance, risk metrics and data limitations from the Niveshaksh research dataset.`,
  };
}

export default async function StockPage({ params }: StockPageProps) {
  const { symbol } = await params;
  const stock = findStock(symbol);

  if (!stock) {
    notFound();
  }

  const windowLabel = `${formatDate(siteConfig.studyWindow.start)} – ${formatDate(
    siteConfig.studyWindow.end,
  )}`;

  const evidenceRows = [
    {
      label: "Price source",
      value: "Vendor OHLCV (T3). Not connected to this preview.",
    },
    {
      label: "Coverage",
      value: `Daily closes across the study window, ${windowLabel}.`,
    },
    {
      label: "Data freshness",
      value: "Unavailable until backend integration.",
    },
    {
      label: "Benchmark",
      value: "NIFTY 50 price index (^NSEI); no total-return index.",
    },
    {
      label: "Corporate actions",
      value: "Cash dividends in the window, from a secondary source (T4).",
    },
  ];

  return (
    <div className="space-y-8">
      <div>
        <Link
          href="/markets"
          className="inline-flex items-center gap-1.5 rounded text-xs font-medium text-muted hover:text-brand-900 focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas focus-visible:outline-none dark:hover:text-foreground"
        >
          <ArrowLeft aria-hidden="true" className="size-3.5" />
          Back to Markets & Research
        </Link>

        <div className="mt-4">
          <InstrumentIdentity
            kindLabel="Stock"
            name={stock.name}
            identifier={stock.symbol}
            identifierLabel="NSE symbol"
            category={stock.category}
            availability={stock.availability}
            dataNote={stock.dataNote}
            windowLabel={windowLabel}
            icon={LineChart}
          />
        </div>
      </div>

      <HistoricalChartPanel
        id="historical-price-heading"
        title="Historical price"
        description="Daily close and total-return series for the research window. The panel is ready for Engine 3 history data."
        seriesLabel="Daily OHLCV + TR"
        windowLabel={windowLabel}
        emptyTitle="Historical price series not connected"
        emptyDescription="Price and total-return series will render here once the backend serves the frozen research data. No sample or simulated line is drawn in this preview."
      />

      <MetricPanel
        id="stock-metrics-heading"
        title="Risk & return metrics"
        description="The structured fields Engine 3 will populate from stored prices, dividends and the NIFTY 50 benchmark."
        metrics={stockMetrics}
        footnote="Field definitions follow GET /api/v1/market/{symbol}/metrics and the Engine 3 metric table. No values are displayed until the backend is connected."
      />

      <div className="grid gap-6 xl:grid-cols-2">
        <RiskAnomalyPanel />

        <DataSourcePanel
          id="stock-evidence-heading"
          title="Evidence & data limitations"
          description="Where the series will come from, what was assumed, and what could make a result misleading."
          rows={evidenceRows}
          assumptions={stockAssumptions}
          limitations={stockLimitations}
        />
      </div>
    </div>
  );
}
