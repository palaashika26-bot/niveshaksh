import { CircleDashed, CircleCheck, CircleX, CircleHelp } from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  VerdictBadge,
} from "@/components/ui";
import type { LucideIcon } from "lucide-react";
import type { Verdict } from "@/types";

/**
 * Verification result area (docs/04_ENGINE_DESIGN.md §2.4).
 *
 * Supports exactly three verdicts. Until Engine 1 is connected this renders an
 * honest empty state — never a fabricated verdict.
 */

export const VERDICTS: readonly {
  verdict: Verdict;
  label: string;
  meaning: string;
  icon: LucideIcon;
}[] = [
  {
    verdict: "SUPPORTED",
    label: "Supported",
    meaning:
      "A filed value exists in the collected primary source, on the same accounting basis and period, and the claimed value is within tolerance of it.",
    icon: CircleCheck,
  },
  {
    verdict: "CONTRADICTED",
    label: "Contradicted",
    meaning:
      "A filed value exists on the same basis and period, but the claimed value differs from it beyond tolerance. A difference does not by itself establish fraud or misconduct.",
    icon: CircleX,
  },
  {
    verdict: "INCONCLUSIVE",
    label: "Inconclusive",
    meaning:
      "Insufficient evidence to decide: period not covered, no filed value, accounting-basis mismatch, document not in the collected set, or unresolved definition. A claim without sufficient supporting evidence may be marked INCONCLUSIVE.",
    icon: CircleHelp,
  },
];

export function VerificationResult() {
  return (
    <Card className="flex h-full flex-col" aria-labelledby="verification-result-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex items-center justify-between gap-3">
          <CardTitle id="verification-result-heading">Verification result</CardTitle>
          <Badge variant="neutral">No analysis yet</Badge>
        </div>
        <CardDescription>
          The verdict appears here once Engine 1 (Financial Information
          Credibility) is integrated. No result is generated in this preview.
        </CardDescription>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-6 pt-5">
        {/* Result slot */}
        <section aria-label="Verdict" className="rounded-lg border border-dashed border-border-strong bg-surface-muted">
          <EmptyState
            icon={CircleDashed}
            title="No verification results yet"
            description="Verification results will appear here after the verification engine (Engine 1) is integrated. No verdict has been assigned; nothing has been checked against a source document."
            className="px-6 py-12"
          />
        </section>

        {/* Exactly three verdicts */}
        <section aria-labelledby="verdicts-heading" className="space-y-3">
          <h3
            id="verdicts-heading"
            className="text-xs font-semibold tracking-[0.14em] text-subtle uppercase"
          >
            Possible verdicts
          </h3>
          <ul className="space-y-2.5">
            {VERDICTS.map(({ verdict, meaning, icon: Icon }) => (
              <li
                key={verdict}
                className="rounded-lg border border-border bg-surface-muted p-4"
              >
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="flex size-7 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-muted">
                    <Icon aria-hidden="true" className="size-4" />
                  </span>
                  <VerdictBadge verdict={verdict} />
                  <code className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px] font-semibold tracking-wide text-muted tabular">
                    {verdict}
                  </code>
                </div>
                <p className="mt-2.5 text-sm leading-6 text-muted">{meaning}</p>
              </li>
            ))}
          </ul>
        </section>
      </CardContent>
    </Card>
  );
}
