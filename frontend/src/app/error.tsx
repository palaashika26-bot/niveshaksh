"use client";

import { Button, ErrorState } from "@/components/ui";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-[55vh] items-center justify-center">
      <ErrorState
        title="Unable to load this view"
        description="An unexpected error interrupted rendering. Try again; if the problem continues, share the reference below."
        reference={error.digest}
        action={<Button onClick={() => reset()}>Try again</Button>}
        className="w-full max-w-lg rounded-lg border border-border bg-surface shadow-card"
      />
    </div>
  );
}
