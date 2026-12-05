import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";

import { ClaimForm, TransparencySection } from "@/components/verify";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  PageHeading,
} from "@/components/ui";

export const metadata: Metadata = {
  title: "Financial Information Verification",
  description:
    "Check a structured financial claim against available primary-source company disclosures.",
};

export default function VerificationPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 1 · Financial Information Credibility"
        title="Financial Information Verification"
        description="Check whether a financial claim is supported by available primary-source company disclosures — revenue, net profit and EPS against the filed value, with page-level evidence."
      />


      {/* A. Claim input section */}
      <Card id="claim-input" aria-labelledby="claim-input-heading" className="scroll-mt-20">
        <CardHeader className="border-b border-border pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <ShieldCheck aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <CardTitle id="claim-input-heading">Verify a financial claim</CardTitle>
              <CardDescription className="mt-1">
                Enter the company, period, and figure to compare with the archived filing.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="pt-5">
          <ClaimForm />
        </CardContent>
      </Card>

      {/* E. Transparency and limitations */}
      <TransparencySection />
    </div>
  );
}
