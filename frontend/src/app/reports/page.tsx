import { PlugZap } from "lucide-react";
import type { Metadata } from "next";

import {
  ReportGenerateForm,
  ReportPresentation,
  ReportsList,
  ReportsOverview,
  ReportsTransparency,
} from "@/components/reports";
import { Badge, PageHeading } from "@/components/ui";

export const metadata: Metadata = {
  title: "Investor Reports",
  description:
    "Read and export evidence-backed investor reports assembled from completed Engine 1, Engine 2 and Engine 3 analyses. Backend not connected yet.",
};

export default function ReportsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 4 · Investor Explanation & Report"
        title="Investor Reports"
        description="Present financial research and analysis results in a structured, understandable and evidence-backed format."
        actions={
          <Badge variant="warning" dot>
            Backend not connected
          </Badge>
        }
      />

      {/* Honest backend status */}
      <div className="flex gap-2.5 rounded-lg border border-warning-200 bg-warning-50 px-4 py-3">
        <PlugZap
          aria-hidden="true"
          className="mt-0.5 size-4 shrink-0 text-warning-700"
        />
        <p className="text-sm leading-6 text-warning-800">
          <span className="font-medium">Backend not connected yet.</span> This
          is an interface preview. Engine 4 is not wired up, so no report is
          generated, stored or exported. Analysis IDs entered here stay in your
          browser and nothing is uploaded.
        </p>
      </div>

      <ReportsOverview />

      <ReportGenerateForm />

      <ReportsList />

      <ReportPresentation />

      <ReportsTransparency />
    </div>
  );
}
