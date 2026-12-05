import { AnomalyList } from "@/components/instruments/live-risk";
import { LiveInstrument } from "@/components/instruments/live-instrument";
import { ArrowLeft, LineChart } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { InstrumentIdentity } from "@/components/instruments";
import { formatDate } from "@/lib/format";
import { findStock, stocks } from "@/lib/instruments";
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
    description: `Historical research for ${stock.name}: historical performance, risk metrics and data limitations from the Niveshaksh research dataset.`,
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

      <LiveInstrument kind="stock" id={stock.symbol} />
      <AnomalyList symbol={stock.symbol} />
    </div>
  );
}
