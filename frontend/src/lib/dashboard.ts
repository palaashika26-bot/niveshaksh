import { Activity, LineChart, ScanSearch, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import type { EngineCode } from "@/types";

/**
 * Dashboard content definitions.
 *
 * Everything here describes the product and its current build state. No metric,
 * price, ratio or analysis result belongs in this file — the dashboard is a
 * front-end preview and does not display financial figures.
 */

export type EngineReadinessStatus =
  | "Frontend preview"
  | "Not connected"
  | "Under development";

export type DashboardEngine = {
  id: EngineCode;
  name: string;
  /** One sentence used in the welcome overview. */
  summary: string;
  /** Responsibility taken from docs/04_ENGINE_DESIGN.md. */
  purpose: string;
  status: EngineReadinessStatus;
  statusNote: string;
  href: string;
  linkLabel: string;
};

export const dashboardEngines: readonly DashboardEngine[] = [
  {
    id: "E1",
    name: "Financial Information Credibility",
    summary:
      "Checks a claimed financial figure against the filing that should contain it.",
    purpose:
      "Decides whether one claimed financial figure is supported by an original company filing, and shows exactly where in the filing that conclusion comes from.",
    status: "Frontend preview",
    statusNote: "No filing data is connected in this build.",
    href: "/verify",
    linkLabel: "Open Financial Verification",
  },
  {
    id: "E2",
    name: "Financial Claim and Influencer Analysis",
    summary:
      "Reads promotional content for claims, omissions and warning language.",
    purpose:
      "Analyses promotional financial content: what is being claimed, which claims can be checked, which language patterns are associated with unrealistic promises, and what is missing.",
    status: "Frontend preview",
    statusNote: "No claim corpus, OCR or extraction pipeline is connected.",
    href: "/claims",
    linkLabel: "Open AI Claim Analyser",
  },
  {
    id: "E3",
    name: "Risk–Return Intelligence",
    summary:
      "Computes historical return, risk and unusual-movement facts from price data.",
    purpose:
      "Computes historical returns, risk and unusual-movement flags deterministically from stored price, dividend and NAV data, and explains them with their assumptions.",
    status: "Frontend preview",
    statusNote: "No price or NAV series is connected in this build.",
    href: "/risk",
    linkLabel: "Open Risk & Anomalies",
  },
  {
    id: "E4",
    name: "Investor Explanation and Reporting",
    summary:
      "Explains results in plain language, with the evidence and limits attached.",
    purpose:
      "Turns stored engine outputs into a short, plain-language report that an investor can read without statistical training — without adding a single new fact.",
    status: "Frontend preview",
    statusNote: "No completed analyses exist to compose a report from.",
    href: "/reports",
    linkLabel: "Open Reports",
  },
];

export type QuickAccessCard = {
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
  actionLabel: string;
};

export const quickAccessCards: readonly QuickAccessCard[] = [
  {
    title: "Stock & Mutual Fund Analysis",
    description:
      "Explore historical financial performance and risk indicators.",
    href: "/markets",
    icon: LineChart,
    actionLabel: "Explore markets",
  },
  {
    title: "Financial Verification",
    description:
      "Compare financial claims against available primary-source evidence.",
    href: "/verify",
    icon: ShieldCheck,
    actionLabel: "Verify a claim",
  },
  {
    title: "AI Claim Analyser",
    description:
      "Examine financial claims for promotional language, missing disclosures and warning indicators.",
    href: "/claims",
    icon: ScanSearch,
    actionLabel: "Analyse a claim",
  },
  {
    title: "Risk & Anomalies",
    description:
      "Explore historical risk measures and unusual market observations.",
    href: "/risk",
    icon: Activity,
    actionLabel: "Review risk",
  },
];

export const transparencyPoints: readonly string[] = [
  "This is a development preview. The analysis engines and backend are not connected, so nothing on this screen checks a real claim or live market data.",
  "Financial information and analysis will depend on the source data available to Niveshaksh, and on when that data was collected.",
  "A finding is only as strong as its evidence. Read each result together with the document, page and limitations shown beside it.",
  "An unusual price or volume observation is a flag to investigate. On its own, it does not prove market manipulation or fraud.",
  "Niveshaksh is an educational research tool. It does not provide personalised investment advice, price targets, or buy, sell or hold recommendations.",
];
