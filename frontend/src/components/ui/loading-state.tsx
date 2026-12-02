import { Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";

import { Skeleton } from "./skeleton";

export type LoadingStateProps = {
  label?: string;
  description?: string;
  className?: string;
};

export function LoadingState({
  label = "Loading",
  description,
  className,
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center gap-4 px-6 py-16 text-center",
        className,
      )}
    >
      <span className="flex size-10 items-center justify-center rounded-lg border border-border bg-surface text-brand-700 shadow-card">
        <Loader2 aria-hidden="true" className="size-4 animate-spin" />
      </span>
      <div className="space-y-1.5">
        <p className="text-sm font-medium text-foreground">{label}</p>
        {description ? (
          <p className="max-w-sm text-sm leading-6 text-muted">{description}</p>
        ) : null}
      </div>
      <div className="mt-1 w-full max-w-xs space-y-2" aria-hidden="true">
        <Skeleton className="mx-auto h-2.5 w-4/5" />
        <Skeleton className="mx-auto h-2.5 w-3/5" />
      </div>
    </div>
  );
}
