import { ClipboardList, FileText, Link2, ScanText, Scale, Hash, FileCheck } from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";

/**
 * Evidence panel (docs/02_API_CONTRACT.md §D.2; docs/04_ENGINE_DESIGN.md §2.3, §2.6).
 *
 * Designed to eventually render page-level evidence from Engine 1. Until then
 * it shows an honest empty state plus the fields that will appear. No document
 * name, page number, hash, value or citation is fabricated.
 */

export type EvidenceField = {
  label: string;
  description: string;
  icon: typeof FileText;
};

export const EVIDENCE_FIELDS: readonly EvidenceField[] = [
  { label: "Source document name", description: "Filed document title.", icon: FileText },
  { label: "Document type", description: "e.g. financial results, annual report, investor presentation.", icon: ClipboardList },
  { label: "Reporting period", description: "Period the document covers.", icon: FileCheck },
  { label: "Page number", description: "1-based page of the cited line.", icon: ScanText },
  { label: "Original source / publisher reference", description: "Publisher link to the original document.", icon: Link2 },
  { label: "SHA-256 document hash", description: "Integrity anchor, when available.", icon: Hash },
  { label: "Claimed value vs reported value", description: "Your figure alongside the filed figure, with difference and tolerance.", icon: Scale },
  { label: "Explanation of comparison", description: "How the verdict was reached, and any missing data or limitations.", icon: ClipboardList },
];

export function EvidencePanel() {
  return (
    <Card className="flex h-full flex-col" aria-labelledby="evidence-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex items-center justify-between gap-3">
          <CardTitle id="evidence-heading">Evidence</CardTitle>
          <Badge variant="neutral">No evidence</Badge>
        </div>
        <CardDescription>
          Source documents and page-level citations supporting a verdict. A
          SUPPORTED or CONTRADICTED verdict requires at least one evidence item;
          nothing is shown when no evidence exists.
        </CardDescription>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-6 pt-5">
        <section
          aria-label="Evidence"
          className="rounded-lg border border-dashed border-border-strong bg-surface-muted"
        >
          <EmptyState
            icon={FileText}
            title="No evidence available"
            description="When Engine 1 is connected, source document name, document type, reporting period, page number, original source reference, SHA-256 hash, claimed vs reported value and the comparison explanation will appear here. No citations are invented."
            className="px-6 py-12"
          />
        </section>

        <section aria-labelledby="evidence-fields-heading" className="space-y-3">
          <h3
            id="evidence-fields-heading"
            className="text-xs font-semibold tracking-[0.14em] text-subtle uppercase"
          >
            Evidence fields
          </h3>
          <dl className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface-muted">
            {EVIDENCE_FIELDS.map(({ label, description, icon: Icon }) => (
              <div key={label} className="flex items-start justify-between gap-4 px-4 py-3">
                <dt className="flex min-w-0 items-start gap-2.5">
                  <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded border border-border bg-surface text-subtle">
                    <Icon aria-hidden="true" className="size-3.5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-medium text-foreground">{label}</span>
                    <span className="mt-0.5 block text-xs leading-5 text-muted">{description}</span>
                  </span>
                </dt>
                <dd className="m-0 shrink-0 text-sm text-subtle" aria-hidden="true">
                  &mdash;
                </dd>
              </div>
            ))}
          </dl>
          <p className="text-xs leading-5 text-subtle">
            Values are shown only from real, retrieved source documents. Fields
            remain empty until evidence is available; SHA-256 appears only when
            a document hash exists.
          </p>
        </section>
      </CardContent>
    </Card>
  );
}
