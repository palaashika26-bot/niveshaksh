import type { Metadata } from "next";

import { LiveMarkets } from "@/components/markets/live-markets";
import { PageHeading } from "@/components/ui";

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
      />

      <div className="mt-6">
        <LiveMarkets />
      </div>
    </div>
  );
}
