import type { LucideIcon } from "lucide-react";

import { Badge, EmptyState, PageHeading } from "@/components/ui";

export type PagePlaceholderProps = {
  eyebrow: string;
  title: string;
  description: string;
  icon: LucideIcon;
  note?: string;
};

export function PagePlaceholder({
  eyebrow,
  title,
  description,
  icon,
  note,
}: PagePlaceholderProps) {
  return (
    <div>
      <PageHeading
        eyebrow={eyebrow}
        title={title}
        description={description}
        actions={
          <Badge variant="warning" dot>
            Planned
          </Badge>
        }
      />

      <div className="mt-6 rounded-lg border border-border bg-surface shadow-card">
        <EmptyState
          icon={icon}
          title="This section is not built yet"
          description="The route and navigation are in place. No financial data, analysis or report is available here yet."
          action={<Badge variant="neutral">Interface preview</Badge>}
          className="px-6 py-20"
        />
      </div>

      {note ? (
        <p className="mt-4 text-xs leading-5 text-subtle">{note}</p>
      ) : null}
    </div>
  );
}
