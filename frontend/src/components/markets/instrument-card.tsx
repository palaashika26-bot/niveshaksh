import { ArrowRight, Landmark, LineChart } from "lucide-react";
import Link from "next/link";

import {
  Badge,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";
import {
  instrumentHref,
  instrumentIdentifier,
  type Instrument,
} from "@/lib/instruments";

export function InstrumentCard({ instrument }: { instrument: Instrument }) {
  const Icon = instrument.kind === "stock" ? LineChart : Landmark;
  const typeLabel = instrument.kind === "stock" ? "Stock" : "Mutual fund";

  return (
    <Link
      href={instrumentHref(instrument)}
      className="group/card block h-full rounded-lg focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas focus-visible:outline-none"
    >
      <Card className="flex h-full flex-col transition-colors group-hover/card:border-brand-300">
        <CardHeader className="flex-1">
          <div className="flex items-start justify-between gap-3">
            <span className="flex size-9 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <Icon aria-hidden="true" className="size-4" />
            </span>
            <Badge variant="brand">{typeLabel}</Badge>
          </div>

          <CardTitle className="mt-3">{instrument.name}</CardTitle>
          <p className="mt-1 font-mono text-xs text-subtle tabular">
            {instrumentIdentifier(instrument)}
          </p>
          <CardDescription className="mt-1">
            {instrument.category}
          </CardDescription>

          <div className="mt-3">
            <Badge variant="neutral" dot>
              {instrument.availability}
            </Badge>
          </div>

          {instrument.dataNote ? (
            <p className="mt-3 text-xs leading-5 text-warning-700">
              {instrument.dataNote}
            </p>
          ) : null}
        </CardHeader>

        <div className="mt-auto flex items-center gap-1.5 border-t border-border px-5 py-3 text-xs font-medium text-brand-700 sm:px-6">
          Open research
          <ArrowRight
            aria-hidden="true"
            className="size-3.5 transition-transform group-hover/card:translate-x-0.5"
          />
        </div>
      </Card>
    </Link>
  );
}
