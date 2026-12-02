import { LoadingState } from "@/components/ui";

export default function Loading() {
  return (
    <div className="flex min-h-[55vh] items-center justify-center">
      <LoadingState
        label="Preparing the workspace"
        description="Loading the requested Niveshaksh view."
        className="w-full max-w-lg rounded-lg border border-border bg-surface shadow-card"
      />
    </div>
  );
}
