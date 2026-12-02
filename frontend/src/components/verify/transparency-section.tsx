import { ShieldCheck, TriangleAlert } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui";
import { siteConfig } from "@/lib/site";

/**
 * Transparency and limitations (docs/04_ENGINE_DESIGN.md; docs/02_API_CONTRACT.md).
 * Required honest wording; no investment advice; no fraud determination.
 */

const LIMITATIONS: readonly string[] = [
  "Verification depends on the source documents that are actually available in the collected corpus; nothing is checked against live filings or unavailable documents.",
  "A claim without sufficient supporting evidence may be marked INCONCLUSIVE; a missing document or uncovered period is never guessed.",
  "A difference between a claimed value and a reported value does not automatically establish fraud or misconduct.",
  "Results should be interpreted with their evidence and limitations: accounting basis, period, unit, source tier and tolerance all affect comparison.",
];

export function TransparencySection() {
  return (
    <Card aria-labelledby="transparency-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex items-center gap-2.5">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
            <ShieldCheck aria-hidden="true" className="size-4" />
          </span>
          <CardTitle id="transparency-heading">Transparency and limitations</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <ul className="space-y-3">
          {LIMITATIONS.map((text) => (
            <li key={text} className="flex items-start gap-2.5 text-sm leading-6 text-muted">
              <span
                aria-hidden="true"
                className="mt-2 size-1.5 shrink-0 rounded-full bg-brand-500"
              />
              <span>{text}</span>
            </li>
          ))}
        </ul>

        <div className="flex items-start gap-2.5 rounded-md border border-warning-200 bg-warning-50 px-3 py-2.5">
          <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-warning-700" />
          <p className="text-sm leading-6 text-warning-800">
            Educational use only. {siteConfig.disclaimer} Verification checks
            arithmetic against documents; it does not attribute intent, name
            anyone as responsible, or provide investment advice.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
