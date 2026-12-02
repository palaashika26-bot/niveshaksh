"use client";

import { X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Button } from "@/components/ui";
import {
  isNavigationItemActive,
  navigationSections,
} from "@/lib/navigation";
import { siteConfig } from "@/lib/site";

import { NavigationItem } from "./navigation-item";

export type SidebarContentProps = {
  onNavigate?: () => void;
  onClose?: () => void;
};

export function SidebarContent({ onNavigate, onClose }: SidebarContentProps) {
  const pathname = usePathname();

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-16 shrink-0 items-center justify-between gap-3 border-b border-border px-4">
        <Link
          href="/"
          onClick={onNavigate}
          className="flex min-w-0 items-center gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
        >
          <span
            aria-hidden="true"
            className="flex size-9 shrink-0 items-center justify-center rounded-md bg-brand-900 text-sm font-semibold text-white dark:text-black"
          >
            N
          </span>
          <span className="min-w-0 leading-tight">
            <span className="block truncate text-sm font-semibold tracking-tight text-foreground">
              {siteConfig.name}
            </span>
            <span className="block truncate text-[11px] text-subtle">
              {siteConfig.descriptor}
            </span>
          </span>
        </Link>

        {onClose ? (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close navigation menu"
            onClick={onClose}
            className="shrink-0"
          >
            <X aria-hidden="true" />
          </Button>
        ) : null}
      </div>

      <nav
        aria-label="Primary"
        className="min-h-0 flex-1 overflow-y-auto px-3 py-5"
      >
        <div className="space-y-6">
          {navigationSections.map((section) => {
            const headingId = `nav-section-${section.label
              .toLowerCase()
              .replace(/\s+/g, "-")}`;

            return (
              <div key={section.label}>
                <p
                  id={headingId}
                  className="px-3 pb-2 text-[10px] font-semibold tracking-[0.18em] text-subtle uppercase"
                >
                  {section.label}
                </p>
                <ul aria-labelledby={headingId} className="space-y-0.5">
                  {section.items.map((item) => (
                    <NavigationItem
                      key={item.href}
                      href={item.href}
                      label={item.label}
                      icon={item.icon}
                      active={isNavigationItemActive(pathname, item)}
                      onNavigate={onNavigate}
                    />
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      </nav>

      <div className="shrink-0 border-t border-border p-3">
        <div className="rounded-md border border-border bg-surface-muted p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-foreground">
            <span
              aria-hidden="true"
              className="size-1.5 rounded-full bg-warning-600"
            />
            Demo environment
          </div>
          <p className="mt-1 text-xs leading-5 text-muted">
            Engines are not connected. This interface is a preview.
          </p>
        </div>
        <p className="mt-3 px-1 text-[11px] text-subtle">
          {siteConfig.name} · Phase 2
        </p>
      </div>
    </div>
  );
}
