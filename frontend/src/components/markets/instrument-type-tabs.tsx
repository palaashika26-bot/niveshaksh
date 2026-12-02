"use client";

import { cn } from "@/lib/utils";
import type { InstrumentType } from "@/lib/instruments";

export type InstrumentTypeTabsProps = {
  value: InstrumentType;
  counts: Record<InstrumentType, number>;
  onChange: (value: InstrumentType) => void;
  className?: string;
};

const options: readonly { value: InstrumentType; label: string }[] = [
  { value: "stock", label: "Stocks" },
  { value: "fund", label: "Mutual Funds" },
];

/** Segmented control built from toggle buttons for predictable keyboard use. */
export function InstrumentTypeTabs({
  value,
  counts,
  onChange,
  className,
}: InstrumentTypeTabsProps) {
  return (
    <div
      role="group"
      aria-label="Filter by instrument type"
      className={cn(
        "inline-flex w-full rounded-md border border-border bg-surface p-0.5 shadow-card sm:w-auto",
        className,
      )}
    >
      {options.map((option) => {
        const active = value === option.value;

        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={cn(
              "inline-flex h-9 flex-1 items-center justify-center gap-2 rounded px-3 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-1 focus-visible:outline-none sm:flex-none",
              active
                ? "bg-brand-900 text-white shadow-card dark:text-black"
                : "text-muted hover:bg-brand-50 hover:text-brand-900 dark:hover:text-foreground",
            )}
          >
            {option.label}
            <span
              className={cn(
                "rounded px-1.5 py-0.5 text-[11px] tabular",
                active
                  ? "bg-white/15 text-white"
                  : "bg-surface-muted text-subtle",
              )}
            >
              {counts[option.value]}
            </span>
          </button>
        );
      })}
    </div>
  );
}
