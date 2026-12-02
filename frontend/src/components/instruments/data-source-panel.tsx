import { Database } from "lucide-react";

import { Card, CardContent, CardHeader } from "@/components/ui";
import type { Assumption, Limitation } from "@/types";

export type DataSourceRow = {
  label: string;
  value: string;
};

export type DataSourcePanelProps = {
  id: string;
  title: string;
  description: string;
  rows: readonly DataSourceRow[];
  assumptions: readonly Assumption[];
  limitations: readonly Limitation[];
};

export function DataSourcePanel({
  id,
  title,
  description,
  rows,
  assumptions,
  limitations,
}: DataSourcePanelProps) {
  return (
    <section aria-labelledby={id} className="min-w-0">
      <Card className="h-full">
        <CardHeader className="pb-4">
          <div className="flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <Database aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <h2
                id={id}
                className="text-base font-semibold tracking-tight text-foreground"
              >
                {title}
              </h2>
              <p className="mt-1 text-sm leading-6 text-muted">{description}</p>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-6">
          <dl className="grid gap-4 sm:grid-cols-2">
            {rows.map((row) => (
              <div key={row.label} className="min-w-0">
                <dt className="text-[10px] font-semibold tracking-[0.14em] text-subtle uppercase">
                  {row.label}
                </dt>
                <dd className="mt-1 text-sm leading-6 text-foreground">
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>

          <div>
            <h3 className="text-xs font-semibold tracking-[0.14em] text-subtle uppercase">
              Calculation assumptions
            </h3>
            <ul className="mt-2 space-y-2">
              {assumptions.map((assumption) => (
                <li
                  key={assumption.id}
                  className="flex gap-2 text-xs leading-5 text-muted"
                >
                  <span className="shrink-0 font-mono text-[11px] text-brand-700">
                    {assumption.id}
                  </span>
                  <span>{assumption.text}</span>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold tracking-[0.14em] text-subtle uppercase">
              Known limitations
            </h3>
            <ul className="mt-2 space-y-2">
              {limitations.map((limitation) => (
                <li
                  key={limitation.id}
                  className="flex gap-2 text-xs leading-5 text-muted"
                >
                  <span className="shrink-0 font-mono text-[11px] text-warning-700">
                    {limitation.id}
                  </span>
                  <span>{limitation.text}</span>
                </li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>
    </section>
  );
}
