import {
  FileSearch,
  History,
  Info,
  Printer,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";

import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";

const REPORT_SECTIONS = [
  {
    id: "summary",
    heading: "Summary",
    icon: FileSearch,
    body: "What was checked, the verdict, the period analysed and the single most important limitation.",
    requiresE3: false,
  },
  {
    id: "claim_assessment",
    heading: "Claim assessment",
    icon: ShieldAlert,
    body: "Claimed versus filed value, difference, tolerance, and the document and page evidence supplied by the referenced analyses.",
    requiresE3: false,
  },
  {
    id: "historical_performance",
    heading: "Historical performance",
    icon: History,
    body: "Total return, benchmark return and the study window, stated on the documented basis.",
    requiresE3: true,
  },
  {
    id: "risk",
    heading: "Risk explanation",
    icon: TriangleAlert,
    body: "Volatility, drawdown and VaR in plain language, including what they do not mean.",
    requiresE3: true,
  },
  {
    id: "limitations",
    heading: "What is uncertain",
    icon: Info,
    body: "Missing data, unverified sources, uncollected events and other documented limitations.",
    requiresE3: false,
  },
  {
    id: "sources",
    heading: "Sources",
    icon: FileSearch,
    body: "Filing and vendor references with tier, hash prefix and retrieval date when supplied.",
    requiresE3: false,
  },
] as const;

const REPORT_FIELDS =
  "report_id, status, title, generated_at, methodology_version, sections, sources, limitations, disclaimers, numeric_guard and render_url";

export function ReportPresentation() {
  return (
    <Card aria-labelledby="report-presentation-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <CardTitle id="report-presentation-heading">
              Report presentation
            </CardTitle>
            <CardDescription className="mt-1">
              The fixed Engine 4 section structure. No report is loaded in this
              preview, so nothing is rendered as a completed analysis.
            </CardDescription>
          </div>
          <Badge variant="neutral">No report loaded</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {REPORT_SECTIONS.map((section) => {
            const Icon = section.icon;
            return (
              <div
                key={section.id}
                className="rounded-lg border border-border bg-surface-muted p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <Icon
                      aria-hidden="true"
                      className="size-4 shrink-0 text-brand-700"
                    />
                    <h3 className="text-sm font-semibold text-foreground">
                      {section.heading}
                    </h3>
                  </div>
                  {section.requiresE3 ? (
                    <Badge variant="outline">Needs E3</Badge>
                  ) : null}
                </div>
                <p className="mt-2 text-xs leading-5 text-muted">
                  {section.body}
                </p>
                <code className="mt-3 inline-block rounded bg-surface px-1.5 py-0.5 font-mono text-[10px] text-subtle">
                  {section.id}
                </code>
              </div>
            );
          })}
        </div>

        <div className="rounded-lg border border-border bg-surface-muted px-4 py-3">
          <p className="text-xs leading-5 text-muted">
            <span className="font-medium text-foreground">
              Report-level fields:
            </span>{" "}
            <code className="font-mono text-[11px] text-subtle">
              {REPORT_FIELDS}
            </code>
          </p>
          <p className="mt-2 text-xs leading-5 text-subtle">
            Engine 4 has no separate assumptions section in the documented
            response. Assumptions stay attached to the referenced Engine 1, 2
            and 3 analyses; the report exposes its methodology version at report
            level. No extra section is invented, and{" "}
            <code className="font-mono text-[11px]">numeric_guard.violations</code>{" "}
            must be 0 before a report reaches a client.
          </p>
        </div>

        <div className="flex flex-col gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
          <p className="max-w-2xl text-xs leading-5 text-subtle">
            No report is loaded, so printing is unavailable. The architecture
            uses server-rendered HTML and browser print-to-PDF; this preview
            does not generate or download a PDF.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled
            title="Available only when a generated report is loaded from the backend"
          >
            <Printer aria-hidden="true" />
            Print / Save as PDF
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
