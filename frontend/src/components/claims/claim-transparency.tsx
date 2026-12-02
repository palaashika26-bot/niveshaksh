import { AlertTriangle, Scale, ShieldCheck } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui";
import { siteConfig } from "@/lib/site";

const SAFETY_POINTS = [
  "This tool analyses content. It does not determine whether any person or entity has committed fraud or violated the law.",
  "Indicators such as guaranteed-return language, urgency, or missing disclosures are risk signals, not proof of wrongdoing.",
  "If registration status cannot be verified using an official reference source, it should be labelled unverifiable rather than assumed registered or unregistered.",
  "A claim may be marked as requiring verification, potentially misleading, unsupported, or unverifiable depending on available evidence.",
  "Results depend on the submitted content, extraction quality, and available backend evidence when integrated.",
] as const;

export function ClaimTransparency() {
  return (
    <Card aria-labelledby="claim-transparency-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex items-center gap-2.5">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
            <ShieldCheck aria-hidden="true" className="size-4" />
          </span>
          <CardTitle id="claim-transparency-heading">Limitations &amp; responsible use</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <ul className="space-y-3">
          {SAFETY_POINTS.map((text) => (
            <li key={text} className="flex items-start gap-2.5 text-sm leading-6 text-muted">
              <span aria-hidden="true" className="mt-2 size-1.5 shrink-0 rounded-full bg-brand-500" />
              <span>{text}</span>
            </li>
          ))}
        </ul>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-md border border-border bg-surface-muted px-3 py-3">
            <div className="flex items-center gap-2 text-sm font-medium text-foreground">
              <Scale aria-hidden="true" className="size-4 text-brand-700" />
              Careful language
            </div>
            <p className="mt-1 text-xs leading-5 text-muted">
              Use labels like “potentially misleading claim”, “promotional indicator detected”, “claim requires verification”, or “insufficient supporting evidence”.
            </p>
          </div>
          <div className="rounded-md border border-warning-200 bg-warning-50 px-3 py-3">
            <div className="flex items-center gap-2 text-sm font-medium text-warning-800">
              <AlertTriangle aria-hidden="true" className="size-4 text-warning-700" />
              Not investment advice
            </div>
            <p className="mt-1 text-xs leading-5 text-warning-800">
              {siteConfig.disclaimer} This analysis is for educational review and should be interpreted with evidence and limitations.
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
