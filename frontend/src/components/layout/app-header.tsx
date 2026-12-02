"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";

import { ThemeToggle } from "@/components/theme";
import { Badge, Button } from "@/components/ui";
import {
  findNavigationItem,
  findNavigationSection,
} from "@/lib/navigation";
import { siteConfig } from "@/lib/site";

export type AppHeaderProps = {
  menuOpen: boolean;
  onMenuClick: () => void;
};

export function AppHeader({ menuOpen, onMenuClick }: AppHeaderProps) {
  const pathname = usePathname();
  const currentItem = findNavigationItem(pathname);
  const currentSection = currentItem
    ? findNavigationSection(currentItem)
    : undefined;

  const pageTitle = currentItem?.label ?? "Page not found";
  const sectionLabel = currentSection?.label ?? siteConfig.name;

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Button
          variant="ghost"
          size="icon"
          aria-label="Open navigation menu"
          aria-expanded={menuOpen}
          aria-haspopup="dialog"
          aria-controls="mobile-sidebar"
          onClick={onMenuClick}
          className="shrink-0 lg:hidden"
        >
          <Menu aria-hidden="true" />
        </Button>

        <div className="min-w-0 flex-1">
          <p className="truncate text-[10px] font-semibold tracking-[0.16em] text-subtle uppercase">
            {sectionLabel}
          </p>
          <p className="truncate text-sm font-semibold text-foreground">
            {pageTitle}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <Badge variant="warning" dot className="shrink-0">
            <span className="hidden sm:inline">Engines not connected</span>
            <span className="sm:hidden">Demo</span>
          </Badge>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
