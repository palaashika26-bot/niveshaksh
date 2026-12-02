import { Activity } from "lucide-react";
import type { Metadata } from "next";

import { PagePlaceholder } from "@/components/shared/page-placeholder";

export const metadata: Metadata = {
  title: "Risk & Anomalies",
};

export default function RiskPage() {
  return (
    <PagePlaceholder
      eyebrow="Analysis"
      title="Risk & Anomalies"
      description="Review risk metrics, anomaly flags and event-study context from the historical window."
      icon={Activity}
    />
  );
}
