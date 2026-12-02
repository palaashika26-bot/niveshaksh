import { FileText, Layers, ListChecks } from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";

const REPORT_INPUTS = [
  {
    label: "Compose from",
    value: "1–5 succeeded analyses",
    detail:
      "Each reference must name an existing Engine 1, Engine 2 or Engine 3 analysis owned by this session.",
    icon: Layers,
  },
  {
    label: "Documented sections",
    value: "6 sections",
    detail:
      "Summary, claim assessment, historical performance, risk explanation, limitations and sources.",
    icon: ListChecks,
  },
  {
    label: "Output format",
    value: "HTML",
    detail:
      "The architecture uses server-rendered HTML and browser print-to-PDF. A PDF download is future scope.",
    icon: FileText,
  },
] as const;

export function ReportsOverview() {
  return (
    <Card aria-labelledby="reports-overview-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <FileText aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <CardTitle id="reports-overview-heading">
                Reports overview
              </CardTitle>
              <CardDescription className="mt-1">
                Engine 4 turns stored Engine 1, Engine 2 and Engine 3 outputs
                into a short, evidence-backed investor report.
              </CardDescription>
            </div>
          </div>
          <Badge variant="neutral">No reports loaded</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        <div className="grid gap-3 md:grid-cols-3">
          {REPORT_INPUTS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className="rounded-lg border border-border bg-surface-muted p-4"
              >
                <div className="flex items-center gap-2 text-xs font-medium tracking-wide text-subtle uppercase">
                  <Icon aria-hidden="true" className="size-3.5" />
                  {item.label}
                </div>
                <p className="mt-2 text-sm font-semibold text-foreground">
                  {item.value}
                </p>
                <p className="mt-1 text-xs leading-5 text-muted">
                  {item.detail}
                </p>
              </div>
            );
          })}
        </div>

        <p className="rounded-md border border-border bg-surface px-4 py-3 text-xs leading-5 text-muted">
          Report counts and history are not shown because the backend is not
          connected and the v1 contract does not define a report-list endpoint.
          Nothing here is fabricated.
        </p>
      </CardContent>
    </Card>
  );
}
