import { ArrowRight } from "lucide-react";
import Link from "next/link";

import {
  Badge,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";
import { quickAccessCards } from "@/lib/dashboard";

import { SectionHeading } from "@/components/shared/section-heading";

/** Four primary entry points into the analysis areas. */
export function QuickAccess() {
  return (
    <section aria-labelledby="quick-access-heading" className="space-y-4">
      <SectionHeading
        id="quick-access-heading"
        title="Start an analysis"
        description="Choose an area to explore. Every screen is a front-end preview until the engines are connected."
        action={<Badge variant="neutral">Preview only</Badge>}
      />

      <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {quickAccessCards.map((card) => {
          const Icon = card.icon;

          return (
            <li key={card.href} className="min-w-0">
              <Link
                href={card.href}
                className="group/card block h-full rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
              >
                <Card className="flex h-full flex-col transition-colors group-hover/card:border-brand-300">
                  <CardHeader className="flex-1">
                    <span className="flex size-9 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
                      <Icon aria-hidden="true" className="size-4" />
                    </span>
                    <CardTitle>{card.title}</CardTitle>
                    <CardDescription className="mt-1">
                      {card.description}
                    </CardDescription>
                  </CardHeader>
                  <div className="mt-auto flex items-center gap-1.5 border-t border-border px-5 py-3 text-xs font-medium text-brand-700 sm:px-6">
                    {card.actionLabel}
                    <ArrowRight
                      aria-hidden="true"
                      className="size-3.5 transition-transform group-hover/card:translate-x-0.5"
                    />
                  </div>
                </Card>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
