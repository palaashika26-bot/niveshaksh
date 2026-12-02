import { PlugZap } from "lucide-react";
import type { Metadata } from "next";

import { ClaimInput, ClaimResults, ClaimTransparency } from "@/components/claims";
import { Badge, PageHeading } from "@/components/ui";

export const metadata: Metadata = {
  title: "AI Claim Analyser",
  description:
    "Examine financial claims and promotional investment content for potentially misleading statements, unsupported claims and risk indicators. Backend not connected yet.",
};

export default function ClaimsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 2 · Financial Claim & Influencer Analysis"
        title="AI Claim Analyser"
        description="Help investors examine financial claims and promotional investment content for potentially misleading statements, unsupported claims and risk indicators."
        actions={
          <Badge variant="warning" dot>
            Backend not connected
          </Badge>
        }
      />

      {/* Honest backend status */}
      <div className="flex gap-2.5 rounded-lg border border-warning-200 bg-warning-50 px-4 py-3">
        <PlugZap aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-warning-700" />
        <p className="text-sm leading-6 text-warning-800">
          <span className="font-medium">Backend not connected yet.</span>{" "}
          This is an interface preview. Engine 2 is not wired up, so no claims are
          extracted, no language indicators are detected, no OCR is performed and
          no evidence is retrieved. Text and files entered here stay in your
          browser and are not uploaded.
        </p>
      </div>

      {/* A. Input section */}
      <ClaimInput />

      {/* C. Results layout */}
      <ClaimResults />

      {/* D. Limitations and responsible use */}
      <ClaimTransparency />
    </div>
  );
}
