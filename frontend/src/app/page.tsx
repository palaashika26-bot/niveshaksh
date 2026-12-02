import type { Metadata } from "next";

import {
  EngineReadiness,
  QuickAccess,
  RecentActivity,
  TransparencyPanel,
  WelcomeSection,
} from "@/components/dashboard";
import { siteConfig } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: `Dashboard · ${siteConfig.name}` },
};

export default function DashboardPage() {
  return (
    <div className="space-y-8 lg:space-y-10">
      <WelcomeSection />

      <QuickAccess />

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] xl:gap-8">
        <EngineReadiness />
        <RecentActivity />
      </div>

      <TransparencyPanel />
    </div>
  );
}
