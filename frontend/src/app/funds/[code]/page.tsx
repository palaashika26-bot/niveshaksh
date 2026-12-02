import { ArrowLeft, Landmark } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import {
  DataSourcePanel,
  HistoricalChartPanel,
  InstrumentIdentity,
  MetricPanel,
} from "@/components/instruments";
import { formatDate } from "@/lib/format";
import {
  findFund,
  fundAssumptions,
  fundLimitations,
  fundMetrics,
  funds,
} from "@/lib/instruments";
import { siteConfig } from "@/lib/site";

type FundPageProps = {
  params: Promise<{ code: string }>;
};

export function generateStaticParams() {
  return funds.map((fund) => ({ code: fund.code }));
}

export async function generateMetadata({
  params,
}: FundPageProps): Promise<Metadata> {
  const { code } = await params;
  const fund = findFund(code);

  if (!fund) {
    notFound();
  }

  return {
    title: `${fund.name} (${fund.code})`,
    description: `Research preview for ${fund.name}: NAV history, fund performance, risk context and data limitations from the Niveshaksh research dataset.`,
  };
}

export default async function FundPage({ params }: FundPageProps) {
  const { code } = await params;
  const fund = findFund(code);

  if (!fund) {
    notFound();
  }

  const windowLabel = `${formatDate(siteConfig.studyWindow.start)} – ${formatDate(
    siteConfig.studyWindow.end,
  )}`;

  const evidenceRows = [
    {
      label: "NAV source",
      value:
        "AMFI NAV snapshot with mfapi history mirror (T2/T3). Not connected to this preview.",
    },
    {
      label: "Coverage",
      value: `Daily NAV across the study window, ${windowLabel}.`,
    },
    {
      label: "Data freshness",
      value: "Unavailable until backend integration.",
    },
    {
      label: "Benchmark",
      value:
        "NIFTY 50 price index (^NSEI); no total-return index in the dataset.",
    },
    {
      label: "Scheme type",
      value: fund.category,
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
            kindLabel="Mutual fund"
            name={fund.name}
            identifier={fund.code}
            identifierLabel="Scheme code"
            category={fund.category}
            availability={fund.availability}
            dataNote={fund.dataNote}
            windowLabel={windowLabel}
            icon={Landmark}
          />
        </div>
      </div>

      <HistoricalChartPanel
        id="historical-nav-heading"
        title="Historical NAV"
        description="Daily net asset value for the research window. The panel is ready for Engine 3 fund data."
        seriesLabel="Daily NAV"
        windowLabel={windowLabel}
        emptyTitle="Historical NAV series not connected"
        emptyDescription="NAV history will render here once the backend serves the frozen research data. No sample or simulated NAV line is drawn in this preview."
      />

      <MetricPanel
        id="fund-metrics-heading"
        title="Fund performance & risk"
        description="Documented fund metrics from Engine 3, compared with the NIFTY 50 price index over the common date window."
        metrics={fundMetrics}
        footnote="Field definitions follow GET /api/v1/funds/{fund_id}/metrics and the Engine 3 fund checks. Beta and correlation are documented fund metrics, not stock-only fields. No values are displayed until the backend is connected."
        columns={4}
      />

      <DataSourcePanel
        id="fund-evidence-heading"
        title="Data source & limitations"
        description="Where the NAV series will come from, what was assumed, and what the comparison can and cannot show."
        rows={evidenceRows}
        assumptions={fundAssumptions}
        limitations={fundLimitations}
      />
    </div>
  );
}
