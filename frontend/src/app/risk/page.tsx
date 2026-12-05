import type { Metadata } from "next";

import { LiveRisk } from "@/components/instruments/live-risk";
import { PageHeading } from "@/components/ui";

export const metadata: Metadata = { title: "Risk & Anomalies" };

export default function RiskPage() {
  return (
    <div className="space-y-6">
      <PageHeading eyebrow="Engine 3" title="Risk & Anomalies" description="Review risk metrics and anomaly flags from the historical dataset." />
      <LiveRisk />
    </div>
  );
}
