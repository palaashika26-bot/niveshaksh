"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { useApiRead } from "@/lib/use-api-read";
import { Badge, Button, Card } from "@/components/ui";
import { dashboardEngines } from "@/lib/dashboard";

import { SectionHeading } from "@/components/shared/section-heading";

/** Status per engine, with the responsibility text from the engine design. */
export function EngineReadiness() {
  const status = useApiRead<{ engines: { id: string; state: "ready" | "degraded"; note: string | null }[] }>("/api/v1/system/status");
  return (
    <section aria-labelledby="engine-readiness-heading" className="min-w-0">
      <SectionHeading
        id="engine-readiness-heading"
        title="Engine readiness"
        description="Current availability from the research API."
        action={
          <Badge variant={status.data ? "success" : "warning"} dot>{status.data ? "Dataset loaded" : status.error ? "API unavailable" : "Checking API"}</Badge>
        }
      />

      {status.error && <div className="mt-3 flex flex-wrap items-center gap-3"><p role="alert" className="text-sm text-muted">{status.error}</p><Button variant="outline" onClick={status.retry}>Retry</Button></div>}
      <Card className="mt-4">
        <ul className="divide-y divide-border">
          {dashboardEngines.map((engine) => {
            const current = status.data?.engines.find((row) => row.id === engine.id);
            return (
            <li key={engine.id} className="p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
                <div className="flex min-w-0 items-center gap-3">
                  <span
                    aria-hidden="true"
                    className="flex size-7 shrink-0 items-center justify-center rounded border border-brand-100 bg-brand-50 text-[11px] font-semibold text-brand-800"
                  >
                    {engine.id}
                  </span>
                  <h3 className="min-w-0 text-sm font-semibold text-foreground">
                    {engine.name}
                  </h3>
                </div>
                <Badge variant={current?.state === "ready" ? "success" : "neutral"} dot className="shrink-0">
                  {current?.state === "ready" ? "Ready" : current ? "Degraded" : status.error ? "Unavailable" : "Checking"}
                </Badge>
              </div>

              <p className="mt-2 text-sm leading-6 text-muted sm:pl-10">
                {engine.purpose}
              </p>

              <div className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1 sm:pl-10">
                <Link
                  href={engine.href}
                  className="inline-flex items-center gap-1 rounded text-xs font-medium text-brand-700 underline-offset-4 hover:text-brand-900 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-surface dark:hover:text-foreground"
                >
                  {engine.linkLabel}
                  <ArrowRight aria-hidden="true" className="size-3.5" />
                </Link>
                <span className="text-xs leading-5 text-subtle">
                  {current?.note}
                </span>
              </div>
            </li>
            );
          })}
        </ul>
      </Card>
    </section>
  );
}
