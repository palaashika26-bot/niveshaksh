import { History } from "lucide-react";
import Link from "next/link";

import { buttonVariants, Card, EmptyState } from "@/components/ui";

import { SectionHeading } from "@/components/shared/section-heading";

/**
 * Activity placeholder. Deliberately empty: no analyses, reports, timestamps or
 * users are invented before the backend exists.
 */
export function RecentActivity() {
  return (
    <section aria-labelledby="recent-activity-heading" className="min-w-0">
      <SectionHeading
        id="recent-activity-heading"
        title="Recent activity"
        description="Completed checks and reports, once there are any."
      />

      <Card className="mt-4">
        <EmptyState
          icon={History}
          title="No completed analyses yet"
          description="Completed verifications, claim analyses and reports will appear here once the analysis engines are connected. Nothing is generated or stored in this preview."
          action={
            <Link
              href="/claims"
              className={buttonVariants({ variant: "secondary", size: "sm" })}
            >
              Open AI Claim Analyser
            </Link>
          }
          className="px-6 py-12"
        />
      </Card>
    </section>
  );
}
