import { Activity } from "lucide-react";

import { Card, CardContent, CardHeader } from "@/components/ui";
import { anomalyTests } from "@/lib/instruments";

/**
 * Anomaly screening layout. The deterministic rules are named, but no flag is
 * shown because no series has been retrieved.
 */
export function RiskAnomalyPanel() {
  return (
    <section aria-labelledby="risk-anomalies-heading" className="min-w-0">
      <Card className="h-full">
        <CardHeader className="pb-4">
          <div className="flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <Activity aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <h2
                id="risk-anomalies-heading"
                className="text-base font-semibold tracking-tight text-foreground"
              >
                Risk & anomalies
              </h2>
              <p className="mt-1 text-sm leading-6 text-muted">
                Deterministic screening rules from Engine 3. Flags are listed
                only when a verified price series is available.
              </p>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          <p className="rounded-md border border-warning-200 bg-warning-50 px-3 py-2 text-xs leading-5 text-warning-800">
            An anomaly flag is an observation for further investigation. It is
            not proof of market manipulation or fraud.
          </p>

          <ul className="divide-y divide-border rounded-md border border-border">
            {anomalyTests.map((test) => (
              <li
                key={test.id}
                className="flex flex-col gap-1 p-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-foreground">
                    {test.label}
                  </p>
                  <p className="mt-0.5 text-xs leading-5 text-muted">
                    {test.rule}
                  </p>
                </div>
                <span className="shrink-0 text-xs text-subtle">
                  No flags shown
                </span>
              </li>
            ))}
          </ul>

          <p className="text-xs leading-5 text-subtle">
            Historical flags will appear here after backend integration. No
            simulated flags are generated in this preview.
          </p>
        </CardContent>
      </Card>
    </section>
  );
}
