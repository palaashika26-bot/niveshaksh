import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";
import type { JobStatus, Severity, Verdict } from "@/types";

export type BadgeVariant =
  | "neutral"
  | "brand"
  | "success"
  | "danger"
  | "warning"
  | "info"
  | "outline"
  | "inverse";

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "border-border bg-surface-muted text-muted",
  brand: "border-brand-100 bg-brand-50 text-brand-800",
  success: "border-success-200 bg-success-50 text-success-700",
  danger: "border-danger-200 bg-danger-50 text-danger-700",
  warning: "border-warning-200 bg-warning-50 text-warning-700",
  info: "border-info-200 bg-info-50 text-info-700",
  outline: "border-border-strong bg-transparent text-muted",
  inverse: "border-white/20 bg-white/10 text-white",
};

const dotClasses: Record<BadgeVariant, string> = {
  neutral: "bg-subtle",
  brand: "bg-brand-600",
  success: "bg-success-600",
  danger: "bg-danger-600",
  warning: "bg-warning-600",
  info: "bg-info-600",
  outline: "bg-subtle",
  inverse: "bg-white/80",
};

export type BadgeProps = ComponentProps<"span"> & {
  variant?: BadgeVariant;
  dot?: boolean;
};

export function Badge({
  variant = "neutral",
  dot = false,
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      data-slot="badge"
      className={cn(
        "inline-flex w-fit items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        variantClasses[variant],
        className,
      )}
      {...props}
    >
      {dot ? (
        <span
          aria-hidden="true"
          className={cn("size-1.5 rounded-full", dotClasses[variant])}
        />
      ) : null}
      {children}
    </span>
  );
}

const statusConfig: Record<
  JobStatus,
  { label: string; variant: BadgeVariant }
> = {
  queued: { label: "Queued", variant: "neutral" },
  running: { label: "Running", variant: "info" },
  succeeded: { label: "Succeeded", variant: "success" },
  failed: { label: "Failed", variant: "danger" },
};

export function StatusBadge({
  status,
  className,
}: {
  status: JobStatus;
  className?: string;
}) {
  const config = statusConfig[status];

  return (
    <Badge variant={config.variant} dot className={className}>
      {config.label}
    </Badge>
  );
}

const verdictConfig: Record<
  Verdict,
  { label: string; variant: BadgeVariant }
> = {
  SUPPORTED: { label: "Supported", variant: "success" },
  CONTRADICTED: { label: "Contradicted", variant: "danger" },
  INCONCLUSIVE: { label: "Inconclusive", variant: "warning" },
};

export function VerdictBadge({
  verdict,
  className,
}: {
  verdict: Verdict;
  className?: string;
}) {
  const config = verdictConfig[verdict];

  return (
    <Badge variant={config.variant} dot className={className}>
      {config.label}
    </Badge>
  );
}

const severityConfig: Record<
  Severity,
  { label: string; variant: BadgeVariant }
> = {
  low: { label: "Low", variant: "neutral" },
  medium: { label: "Medium", variant: "warning" },
  high: { label: "High", variant: "danger" },
};

export function SeverityBadge({
  severity,
  className,
}: {
  severity: Severity;
  className?: string;
}) {
  const config = severityConfig[severity];

  return (
    <Badge variant={config.variant} className={className}>
      {config.label}
    </Badge>
  );
}
