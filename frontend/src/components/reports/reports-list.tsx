import { FileClock } from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";

export function ReportsList() {
  return (
    <Card aria-labelledby="reports-list-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle id="reports-list-heading">
              Previously generated reports
            </CardTitle>
            <CardDescription className="mt-1">
              Reports stored for this anonymous session, once report
              generation is connected.
            </CardDescription>
          </div>
          <Badge variant="neutral">No reports</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        <section
          aria-label="Reports list"
          className="rounded-lg border border-dashed border-border-strong bg-surface-muted"
        >
          <EmptyState
            icon={FileClock}
            title="No reports available"
            description="No report-list endpoint is defined in the v1 API contract, and the backend is not connected. No report history, counts or statuses are shown because none can be retrieved."
            className="px-6 py-12"
          />
        </section>

        <p className="rounded-md border border-border bg-surface px-4 py-3 text-xs leading-5 text-muted">
          The documented report endpoints are{" "}
          <code className="rounded bg-surface-muted px-1 py-0.5 font-mono text-[11px]">
            POST /api/v1/reports/generate
          </code>{" "}
          and{" "}
          <code className="rounded bg-surface-muted px-1 py-0.5 font-mono text-[11px]">
            GET /api/v1/reports/&#123;report_id&#125;
          </code>
          . A report opened by ID would show its title, identifier, status,
          generation time, methodology version, sections, sources, limitations
          and disclaimers. No report row or status is invented in this preview.
        </p>
      </CardContent>
    </Card>
  );
}
