import { LiveInstrument } from "@/components/instruments/live-instrument";
import { ArrowLeft, Landmark } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { InstrumentIdentity } from "@/components/instruments";
import { formatDate } from "@/lib/format";
import { findFund, funds } from "@/lib/instruments";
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
    description: `Historical research for ${fund.name}: NAV history, fund performance, risk context and data limitations from the Niveshaksh research dataset.`,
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

      <LiveInstrument kind="fund" id={fund.code} />
    </div>
  );
}
