import { Info, type LucideIcon } from "lucide-react";

import { Badge, Card, CardContent, CardFooter } from "@/components/ui";

export type InstrumentIdentityProps = {
  kindLabel: string;
  name: string;
  identifier: string;
  identifierLabel: string;
  category: string;
  availability: string;
  dataNote?: string;
  windowLabel: string;
  icon: LucideIcon;
};

export function InstrumentIdentity({
  kindLabel,
  name,
  identifier,
  identifierLabel,
  category,
  availability,
  dataNote,
  windowLabel,
  icon: Icon,
}: InstrumentIdentityProps) {
  return (
    <Card>
      <CardContent className="p-5 sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
                <Icon aria-hidden="true" className="size-4" />
              </span>
              <p className="text-xs font-semibold tracking-[0.16em] text-brand-700 uppercase">
                {kindLabel} · {category}
              </p>
            </div>

            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
              {name}
            </h1>

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Badge variant="brand" className="font-mono tabular">
                {identifierLabel} {identifier}
              </Badge>
              <Badge variant="neutral" dot>
                {availability}
              </Badge>
            </div>
          </div>

          <div className="flex flex-col items-start gap-2 lg:items-end">
            <Badge variant="warning" dot>
              Backend not connected
            </Badge>
            <p className="max-w-xs text-xs leading-5 text-subtle lg:text-right">
              Identifiers come from the research inventory. Prices, NAV and
              metrics are not loaded in this preview.
            </p>
          </div>
        </div>

        {dataNote ? (
          <p className="mt-4 rounded-md border border-warning-200 bg-warning-50 px-3 py-2 text-xs leading-5 text-warning-800">
            {dataNote}
          </p>
        ) : null}
      </CardContent>

      <CardFooter className="gap-2 text-xs leading-5 text-muted">
        <Info aria-hidden="true" className="size-3.5 shrink-0" />
        <p>
          Historical research window: {windowLabel}. This is a frozen research
          window, not live market data.
        </p>
      </CardFooter>
    </Card>
  );
}
