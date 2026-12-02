import Link from "next/link";
import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export type NavigationItemProps = {
  href: string;
  label: string;
  icon: LucideIcon;
  active: boolean;
  onNavigate?: () => void;
};

export function NavigationItem({
  href,
  label,
  icon: Icon,
  active,
  onNavigate,
}: NavigationItemProps) {
  return (
    <li>
      <Link
        href={href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group relative flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-surface",
          active
            ? "bg-brand-50 font-medium text-brand-900"
            : "text-muted hover:bg-surface-muted hover:text-foreground",
        )}
      >
        <span
          aria-hidden="true"
          className={cn(
            "absolute inset-y-1.5 left-0 w-0.5 rounded-full",
            active ? "bg-brand-700" : "bg-transparent",
          )}
        />
        <Icon
          aria-hidden="true"
          className={cn(
            "size-4 shrink-0",
            active
              ? "text-brand-700"
              : "text-subtle group-hover:text-muted",
          )}
        />
        <span className="truncate">{label}</span>
      </Link>
    </li>
  );
}
