import { LineChart } from "lucide-react";

import { Badge, Card, CardHeader, EmptyState } from "@/components/ui";

export type HistoricalChartPanelProps = {
  id: string;
  title: string;
  description: string;
  seriesLabel: string;
  windowLabel: string;
  emptyTitle: string;
  emptyDescription: string;
};

/**
 * Chart layout for Engine 3 series. No sample or decorative line is drawn:
 * until the backend supplies a verified series, the panel stays empty.
 */
export function HistoricalChartPanel({
  id,
  title,
  description,
  seriesLabel,
  windowLabel,
  emptyTitle,
  emptyDescription,
}: HistoricalChartPanelProps) {
  return (
    <section aria-labelledby={id}>
      <Card>
        <CardHeader className="border-b border-border pb-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <h2
                id={id}
                className="text-base font-semibold tracking-tight text-foreground"
              >
                {title}
              </h2>
              <p className="mt-1 max-w-2xl text-sm leading-6 text-muted">
                {description}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge variant="outline">{seriesLabel}</Badge>
              <Badge variant="neutral">{windowLabel}</Badge>
            </div>
          </div>
        </CardHeader>

        <EmptyState
          icon={LineChart}
          title={emptyTitle}
          description={emptyDescription}
          action={<Badge variant="neutral">Engine 3 integration pending</Badge>}
          className="px-6 py-14"
        />
      </Card>
    </section>
  );
}
