import type { Metadata } from "next";
import { Info, PlugZap, ShieldCheck } from "lucide-react";

import {
  ClaimForm,
  EvidencePanel,
  TransparencySection,
  VerificationResult,
} from "@/components/verify";
import {
  Badge,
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
    "Check a structured financial claim against available primary-source company disclosures. Backend not connected yet.",
};

export default function VerificationPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow="Engine 1 · Financial Information Credibility"
        title="Financial Information Verification"
        description="Check whether a financial claim is supported by available primary-source company disclosures — revenue, net profit and EPS against the filed value, with page-level evidence."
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
          This is an interface preview. The verification engine (Engine 1) is
          not wired up, so no claims are checked, no verdicts are produced and
          no source documents are retrieved. No data entered here is sent
          anywhere.
        </p>
      </div>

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
                Enter a structured claim. Fields follow the Engine 1 verification
                contract; company coverage and source documents are checked by
                the engine when it is integrated.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="pt-5">
          <ClaimForm />
        </CardContent>
      </Card>

      {/* C + D. Verification result and evidence */}
      <div className="grid gap-6 xl:grid-cols-2">
        <VerificationResult />
        <EvidencePanel />
      </div>

      {/* Contract note: E1 document upload */}
      <div className="flex gap-2 rounded-md border border-border bg-surface px-4 py-3 text-xs leading-5 text-muted">
        <Info aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
        <p>
          Engine 1 accepts a structured claim only; a separate Engine 2 route
          (/claims) is where document or screenshot upload will live. No file
          processing happens here, and no document upload control is offered
          because no backend exists yet.
        </p>
      </div>

      {/* E. Transparency and limitations */}
      <TransparencySection />
    </div>
  );
}
