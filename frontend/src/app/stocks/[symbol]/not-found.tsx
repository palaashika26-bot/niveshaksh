import { SearchX } from "lucide-react";
import Link from "next/link";

import { EmptyState, buttonVariants } from "@/components/ui";

export default function StockNotFound() {
  return (
    <div className="flex min-h-[55vh] items-center justify-center">
      <EmptyState
        icon={SearchX}
        title="Stock not found"
        titleLevel={1}
        description="No stock with this NSE symbol is present in the research inventory. Niveshaksh does not generate placeholder instruments or price data."
        action={
          <Link
            href="/markets"
            className={buttonVariants({ variant: "outline" })}
          >
            Back to Markets & Research
          </Link>
        }
        className="w-full max-w-lg rounded-lg border border-border bg-surface shadow-card"
      />
    </div>
  );
}
