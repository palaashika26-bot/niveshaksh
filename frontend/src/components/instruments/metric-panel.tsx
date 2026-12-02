import { Badge, Card, CardContent } from "@/components/ui";
import type { MetricDefinition } from "@/lib/instruments";
import { SectionHeading } from "@/components/shared/section-heading";

export type MetricPanelProps = {
  id: string;
  title: string;
  description: string;
  metrics: readonly MetricDefinition[];
  footnote: string;
  columns?: 3 | 4;
};

export function MetricPanel({
  id,
  title,
  description,
  metrics,
  footnote,
  columns = 3,
}: MetricPanelProps) {
  const gridClass =
    columns === 4
      ? "sm:grid-cols-2 xl:grid-cols-4"
      : "sm:grid-cols-2 xl:grid-cols-3";

  return (
    <section aria-labelledby={id}>
      <SectionHeading
        id={id}
        title={title}
        description={description}
        action={<Badge variant="warning" dot>Engine 3 not connected</Badge>}
      />

      <ul className={`mt-4 grid gap-4 ${gridClass}`}>
        {metrics.map((metric) => (
          <li key={metric.id} className="min-w-0">
            <Card className="h-full">
              <CardContent className="flex h-full flex-col p-5">
                <div className="flex items-start justify-between gap-3">
                  <h3 className="text-sm font-semibold text-foreground">
                    {metric.label}
                  </h3>
                  <span className="shrink-0 rounded border border-border bg-surface-muted px-1.5 py-0.5 text-[10px] font-medium tracking-wide text-subtle uppercase">
                    {metric.unit}
                  </span>
                </div>

                <p className="mt-3 text-2xl font-semibold text-subtle tabular">
                  <span aria-hidden="true">—</span>
                  <span className="sr-only">Value not available</span>
                </p>
                <p className="mt-1 text-xs text-subtle">
                  Available after Engine 3 is connected
                </p>

                <p className="mt-3 text-xs leading-5 text-muted">
                  {metric.description}
                </p>
              </CardContent>
            </Card>
          </li>
        ))}
      </ul>

      <p className="mt-3 text-xs leading-5 text-subtle">{footnote}</p>
    </section>
  );
}
