import {
  BadgeCheck,
  CircleHelp,
  FileSearch,
  Info,
  ShieldAlert,
  TrendingUp,
  TriangleAlert,
} from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  VerdictBadge,
} from "@/components/ui";
import { siteConfig } from "@/lib/site";

const INTERPRETATION = [
  {
    label: "Verified information",
    icon: BadgeCheck,
    text: "A claim is shown as SUPPORTED only when a referenced Engine 1 verification compares it with a filed value on the same basis, period and unit.",
  },
  {
    label: "Contradicted claims",
    icon: TriangleAlert,
    text: "CONTRADICTED means the claimed value differs from the filed value beyond the documented tolerance. It is not, by itself, a finding of fraud or misconduct.",
  },
  {
    label: "Inconclusive claims",
    icon: CircleHelp,
    text: "INCONCLUSIVE means the available evidence was insufficient or the period, unit or basis could not be matched. A gap is never filled with an assumed value.",
  },
  {
    label: "Potential risk indicators",
    icon: ShieldAlert,
    text: "Promotional or urgency language and missing disclosures are risk signals from documented rules, not proof of manipulation or illegality.",
  },
  {
    label: "Historical performance",
    icon: TrendingUp,
    text: "Returns, volatility, drawdown and VaR are historical, deterministic measurements over a stated window. They do not predict future outcomes.",
  },
  {
    label: "Missing information",
    icon: Info,
    text: "Unavailable analyses and uncollected events are reported as limitations. The report never invents a section, number, citation or verdict.",
  },
] as const;

/** Evidence, traceability and interpretation guidance (docs/04_ENGINE_DESIGN.md §5). */
export function ReportsTransparency() {
  return (
    <Card aria-labelledby="reports-transparency-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <FileSearch aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <CardTitle id="reports-transparency-heading">
                Evidence &amp; transparency
              </CardTitle>
              <CardDescription className="mt-1">
                How report statements stay traceable, and what each status does
                and does not mean.
              </CardDescription>
            </div>
          </div>
          <Badge variant="neutral">Rules, not opinions</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {INTERPRETATION.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className="rounded-lg border border-border bg-surface-muted p-4"
              >
                <div className="flex items-center gap-2">
                  <Icon
                    aria-hidden="true"
                    className="size-4 shrink-0 text-brand-700"
                  />
                  <h3 className="text-sm font-semibold text-foreground">
                    {item.label}
                  </h3>
                </div>
                <p className="mt-2 text-xs leading-5 text-muted">
                  {item.text}
                </p>
              </div>
            );
          })}
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          <div className="rounded-lg border border-border bg-surface-muted p-4">
            <h3 className="text-sm font-semibold text-foreground">
              Traceability rules
            </h3>
            <ul className="mt-3 space-y-2.5">
              {[
                "Every factual sentence carries facts_used identifiers that must exist in the referenced engine outputs.",
                "Claim statements carry evidence_refs that resolve to a stored document id and page when supplied.",
                "The numeric guard blocks any number that cannot be traced to an engine output; a violation fails the job instead of shipping the number.",
                "Section bodies restate supplied facts only. Engine 4 does not query prices or filings and does not perform arithmetic.",
              ].map((text) => (
                <li
                  key={text}
                  className="flex items-start gap-2.5 text-xs leading-5 text-muted"
                >
                  <span
                    aria-hidden="true"
                    className="mt-2 size-1.5 shrink-0 rounded-full bg-brand-500"
                  />
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="space-y-3">
            <div className="rounded-lg border border-border bg-surface-muted p-4">
              <h3 className="text-sm font-semibold text-foreground">
                Verdict labels
              </h3>
              <p className="mt-1 text-xs leading-5 text-muted">
                Verdict values are limited to the three documented states.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <VerdictBadge verdict="SUPPORTED" />
                <VerdictBadge verdict="CONTRADICTED" />
                <VerdictBadge verdict="INCONCLUSIVE" />
              </div>
            </div>

            <div className="rounded-lg border border-warning-200 bg-warning-50 px-4 py-3">
              <h3 className="text-sm font-semibold text-warning-800">
                Not investment advice
              </h3>
              <p className="mt-1 text-xs leading-5 text-warning-800">
                {siteConfig.disclaimer} A report explains stored analysis
                results; it does not recommend buying, selling or holding any
                instrument, and it does not determine that fraud occurred.
              </p>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
