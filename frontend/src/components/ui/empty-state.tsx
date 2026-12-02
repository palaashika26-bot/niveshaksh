import { Inbox, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type EmptyStateProps = {
  icon?: LucideIcon;
  title: string;
  /** Heading level for the title. Use 1 when the empty state is the whole page. */
  titleLevel?: 1 | 2 | 3;
  description?: string;
  action?: ReactNode;
  className?: string;
};

export function EmptyState({
  icon: Icon = Inbox,
  title,
  titleLevel = 2,
  description,
  action,
  className,
}: EmptyStateProps) {
  const Title = `h${titleLevel}` as "h1" | "h2" | "h3";
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center px-6 py-16 text-center",
        className,
      )}
    >
      <span className="flex size-11 items-center justify-center rounded-lg border border-brand-100 bg-brand-50 text-brand-700">
        <Icon aria-hidden="true" className="size-5" />
      </span>
      <Title className="mt-4 text-sm font-semibold text-foreground">{title}</Title>
      {description ? (
        <p className="mt-1.5 max-w-sm text-sm leading-6 text-muted">
          {description}
        </p>
      ) : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}
