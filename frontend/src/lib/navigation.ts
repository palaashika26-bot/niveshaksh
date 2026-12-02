import {
  Activity,
  FileText,
  LayoutDashboard,
  LineChart,
  ScanSearch,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";

export type NavigationItemDefinition = {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
  /**
   * Paths that should keep this item active even when the current route is a
   * child route. `/` is intentionally exact-match only.
   */
  matchPaths?: readonly string[];
};

export type NavigationSection = {
  label: string;
  items: readonly NavigationItemDefinition[];
};

export const navigationSections: readonly NavigationSection[] = [
  {
    label: "Overview",
    items: [
      {
        label: "Dashboard",
        href: "/",
        icon: LayoutDashboard,
        description:
          "The entry point for searching instruments, checking claims and reviewing coverage.",
      },
    ],
  },
  {
    label: "Analysis",
    items: [
      {
        label: "Stock & Mutual Funds",
        href: "/markets",
        icon: LineChart,
        description:
          "Historical price, NAV, return and risk views for the covered instruments and funds.",
        matchPaths: ["/markets", "/stocks", "/funds"],
      },
      {
        label: "Financial Verification",
        href: "/verify",
        icon: ShieldCheck,
        description:
          "Compare a structured financial claim with the filed value and page-level evidence.",
        matchPaths: ["/verify"],
      },
      {
        label: "AI Claim Analyser",
        href: "/claims",
        icon: ScanSearch,
        description:
          "Inspect promotional financial content for claims, risk indicators and missing disclosures.",
        matchPaths: ["/claims"],
      },
      {
        label: "Risk & Anomalies",
        href: "/risk",
        icon: Activity,
        description:
          "Review risk metrics, anomaly flags and event-study context from the historical window.",
        matchPaths: ["/risk"],
      },
    ],
  },
  {
    label: "Workspace",
    items: [
      {
        label: "Reports",
        href: "/reports",
        icon: FileText,
        description:
          "Read and export evidence-backed investor reports assembled from completed analyses.",
        matchPaths: ["/reports"],
      },
    ],
  },
] as const;

export const navigationItems = navigationSections.flatMap(
  (section) => section.items,
);

export function isNavigationItemActive(
  pathname: string,
  item: NavigationItemDefinition,
): boolean {
  const paths = item.matchPaths ?? [item.href];

  return paths.some((path) =>
    path === "/"
      ? pathname === "/"
      : pathname === path || pathname.startsWith(`${path}/`),
  );
}

export function findNavigationItem(
  pathname: string,
): NavigationItemDefinition | undefined {
  return navigationItems.find((item) =>
    isNavigationItemActive(pathname, item),
  );
}

export function findNavigationSection(
  item: NavigationItemDefinition,
): NavigationSection | undefined {
  return navigationSections.find((section) => section.items.includes(item));
}
