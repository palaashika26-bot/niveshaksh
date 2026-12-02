import { Info } from "lucide-react";
import type { Metadata } from "next";

import { MarketsExplorer } from "@/components/markets";
import { Badge, PageHeading } from "@/components/ui";
import { funds, instruments, stocks } from "@/lib/instruments";

export const metadata: Metadata = {
  title: "Markets & Research",
  description:
    "Explore historical stock and mutual fund performance, risk and supporting data.",
};

export default function MarketsPage() {
  return (
    <div>
      <PageHeading
        eyebrow="Analysis"
        title="Markets & Research"
        description="Explore historical stock and mutual fund performance, risk and supporting data."
        actions={
          <Badge variant="warning" dot>
            Backend not connected
          </Badge>
        }
      />

      <div className="mt-4 flex gap-2 rounded-md border border-border bg-surface px-4 py-3 text-xs leading-5 text-muted">
        <Info aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
        <p>
          This page lists only instruments confirmed in the research inventory:{" "}
          {stocks.length} NSE stocks and {funds.length} mutual fund schemes.
          Historical prices, NAV and risk metrics will appear after backend
          integration; nothing here is live market data.
        </p>
      </div>

      <div className="mt-6">
        <MarketsExplorer instruments={instruments} />
      </div>
    </div>
  );
}
