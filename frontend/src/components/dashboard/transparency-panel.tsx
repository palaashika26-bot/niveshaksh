import { ShieldCheck } from "lucide-react";

import { Card, CardContent, CardHeader } from "@/components/ui";
import { transparencyPoints } from "@/lib/dashboard";

/** Plain-language limits of the preview, kept visible but not alarming. */
export function TransparencyPanel() {
  return (
    <section aria-labelledby="transparency-heading">
      <Card>
        <CardHeader className="pb-4">
          <div className="flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <ShieldCheck aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <h2
                id="transparency-heading"
                className="text-base font-semibold tracking-tight text-foreground"
              >
                Data transparency and disclaimer
              </h2>
              <p className="mt-1 text-sm leading-6 text-muted">
                What this preview can and cannot tell you, in plain language.
              </p>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2.5">
            {transparencyPoints.map((point) => (
              <li
                key={point}
                className="flex gap-2.5 text-sm leading-6 text-muted"
              >
                <span
                  aria-hidden="true"
                  className="mt-2.5 size-1.5 shrink-0 rounded-full bg-brand-300"
                />
                <span>{point}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </section>
  );
}
