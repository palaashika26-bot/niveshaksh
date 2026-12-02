import { FileQuestion } from "lucide-react";
import Link from "next/link";

import { EmptyState, buttonVariants } from "@/components/ui";

export default function NotFound() {
  return (
    <div className="flex min-h-[55vh] items-center justify-center">
      <EmptyState
        icon={FileQuestion}
        title="Page not found"
        titleLevel={1}
        description="The page you requested does not exist or has not been built yet."
        action={
          <Link href="/" className={buttonVariants({ variant: "outline" })}>
            Return to dashboard
          </Link>
        }
        className="w-full max-w-lg rounded-lg border border-border bg-surface shadow-card"
      />
    </div>
  );
}
