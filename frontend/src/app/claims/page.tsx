import type { Metadata } from "next";

import { ClaimInput, ClaimTransparency } from "@/components/claims";
import { PageHeading } from "@/components/ui";

export const metadata: Metadata = {
  title: "AI Claim Analyser",
  description:
    "Examine financial claims and promotional investment content for potentially misleading statements, unsupported claims and risk indicators.",
};

export default function ClaimsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 2 · Financial Claim & Influencer Analysis"
        title="AI Claim Analyser"
        description="Help investors examine financial claims and promotional investment content for potentially misleading statements, unsupported claims and risk indicators."
      />


      {/* A. Input section */}
      <ClaimInput />

      {/* D. Limitations and responsible use */}
      <ClaimTransparency />
    </div>
  );
}
