import { AlertTriangle } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type ErrorStateProps = {
  title?: string;
  description?: string;
  reference?: string;
  action?: ReactNode;
  className?: string;
};

export function ErrorState({
  title = "Something went wrong",
  description = "The requested view could not be loaded. Try again, and include the reference below if the problem continues.",
  reference,
  action,
  className,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center px-6 py-16 text-center",
        className,
      )}
    >
      <span className="flex size-11 items-center justify-center rounded-lg border border-danger-200 bg-danger-50 text-danger-600">
        <AlertTriangle aria-hidden="true" className="size-5" />
      </span>
      <h2 className="mt-4 text-sm font-semibold text-foreground">{title}</h2>
      <p className="mt-1.5 max-w-md text-sm leading-6 text-muted">
        {description}
      </p>
      {reference ? (
        <p className="mt-3 text-xs text-subtle">
          Reference: <code className="tabular">{reference}</code>
        </p>
      ) : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}
