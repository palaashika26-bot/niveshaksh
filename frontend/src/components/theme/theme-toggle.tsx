"use client";

import { Moon, Sun } from "lucide-react";

import { Button } from "@/components/ui";

import { useTheme } from "./theme-provider";

/**
 * Global day/night theme toggle for the application header.
 *
 * - Sun icon in Light Mode; Moon icon in Dark Mode.
 * - Native <button>, keyboard accessible (Enter/Space), visible focus ring.
 * - `aria-pressed` reflects Dark Mode; `aria-label` states the action.
 * - Rendered server-side with the default (Light) then synced on mount; it
 *   does not read browser-only APIs during render, so no hydration mismatch.
 */
export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  const label = isDark ? "Switch to light mode" : "Switch to dark mode";

  return (
    <Button
      variant="ghost"
      size="icon"
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      aria-pressed={isDark}
      title={label}
      className="shrink-0"
    >
      {isDark ? (
        <Moon aria-hidden="true" />
      ) : (
        <Sun aria-hidden="true" />
      )}
    </Button>
  );
}
