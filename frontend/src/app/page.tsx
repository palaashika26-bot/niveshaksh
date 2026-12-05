import type { Metadata } from "next";

import {
  EngineReadiness,
  QuickAccess,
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

      <EngineReadiness />

      <TransparencyPanel />
    </div>
  );
}
