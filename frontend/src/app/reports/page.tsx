import type { Metadata } from "next";

import {
  ReportGenerateForm,
  ReportsTransparency,
} from "@/components/reports";
import { PageHeading } from "@/components/ui";

export const metadata: Metadata = {
  title: "Investor Reports",
  description:
    "Read and export evidence-backed investor reports assembled from completed Engine 1, Engine 2 and Engine 3 analyses.",
};

export default function ReportsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 4 · Investor Explanation & Report"
        title="Investor Reports"
        description="Present financial research and analysis results in a structured, understandable and evidence-backed format."
      />


      <ReportGenerateForm />

      <ReportsTransparency />
    </div>
  );
}
