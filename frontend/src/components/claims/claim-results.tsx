import {
  AlertTriangle,
  CircleDashed,
  ClipboardList,
  FileSearch,
  Info,
  ListChecks,
  ShieldAlert,
} from "lucide-react";

import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  SeverityBadge,
} from "@/components/ui";

const RESULT_SECTIONS = [
  {
    id: "extraction-heading",
    title: "Extraction & source text",
    icon: FileSearch,
    description:
      "The text actually extracted from the submitted content, with its source and registered entity phrases.",
    fields: [
      "extraction.input_type",
      "extraction.text_source",
      "extraction.char_count",
      "extraction.claimed_entities[] (text, type, span)",
    ],
    note: "A registration claim is only compared with an official reference source. If no registry is loaded, its status is labelled unverifiable — never assumed registered or unregistered.",
    empty: "No text has been extracted.",
  },
  {
    id: "claims-heading",
    title: "Extracted claims",
    icon: ClipboardList,
    description:
      "Individual financial or investment claims found in the content, with their category, value and verification status.",
    fields: [
      "claims[].claim_id",
      "claims[].claim_text",
      "claims[].claim_category",
      "claims[].claimed_value / claimed_unit",
      "claims[].claimed_period_months",
      "claims[].instrument_symbol",
      "claims[].verification.status / reason",
    ],
    note: "A claim may be labelled potentially misleading, requiring verification, or unsupported by available evidence. A label is not proof of fraud or wrongdoing.",
    empty: "No extracted claims.",
  },
  {
    id: "indicators-heading",
    title: "Promotional & risk indicators",
    icon: ShieldAlert,
    description:
      "Deterministic language indicators such as guaranteed-return language, urgency or FOMO pressure, and unverifiable specificity.",
    fields: [
      "risk_indicators[].code",
      "risk_indicators[].severity",
      "risk_indicators[].span",
      "risk_indicators[].rule_id",
      "risk_indicators[].trigger_text",
      "risk_indicators[].explanation",
    ],
    note: "A promotional indicator detected in content is not proof of fraud, manipulation or wrongdoing. Rules are documented heuristics, not a trained classifier.",
    empty: "No promotional indicators detected.",
  },
  {
    id: "disclosures-heading",
    title: "Missing disclosures",
    icon: AlertTriangle,
    description:
      "Disclosures absent from the submitted content, such as risk warnings, registration numbers, scheme details or period context.",
    fields: [
      "missing_disclosures[].code",
      "missing_disclosures[].text",
    ],
    note: "A missing disclosure is a transparency observation about the content. It does not by itself establish intent or illegality.",
    empty: "No missing disclosures reported.",
  },
  {
    id: "evidence-heading",
    title: "Numbers checked & evidence",
    icon: Info,
    description:
      "Numeric claims that could be routed to Engine 1 or Engine 3, together with their verification status and any source references.",
    fields: [
      "numbers_checked[]",
      "claims[].verification.status / reason",
      "claims[].claimed_value / claimed_unit",
      "extraction.claimed_entities[]",
    ],
    note: "The public E.2 response does not define a separate top-level evidence array; source references appear only inside documented fields when the backend supplies them. No source link is invented. Where evidence is unavailable, the result is described as insufficient supporting evidence or unable to verify from available information.",
    empty: "No numeric checks or source references available.",
  },
  {
    id: "summary-heading",
    title: "Summary & limitations",
    icon: ListChecks,
    description:
      "A short plain-language summary of the analysis and the documented limitations attached to the result.",
    fields: [
      "summary",
      "limitations[].id",
      "limitations[].text",
    ],
    note: "The analysis describes content, not the identity or intent of any person. It is not a finding of fraud or a legal determination.",
    empty: "No summary or limitations available.",
  },
] as const;

export function ClaimResults() {
  return (
    <Card aria-labelledby="claim-results-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle id="claim-results-heading">Analysis results</CardTitle>
            <CardDescription className="mt-1">
              Structured Engine 2 output will appear here after backend
              integration. No analysis has been produced in this preview.
            </CardDescription>
          </div>
          <Badge variant="neutral">No analysis yet</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-6 pt-5">
        <section
          aria-label="Analysis status"
          className="rounded-lg border border-dashed border-border-strong bg-surface-muted"
        >
          <EmptyState
            icon={CircleDashed}
            title="No analysis results yet"
            description="Analysis results will appear here after Engine 2 is connected. No claims have been extracted, no indicators detected, no numbers checked and no sources retrieved."
            className="px-6 py-12"
          />
        </section>

        <section aria-labelledby="result-contents-heading" className="space-y-3">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h3
              id="result-contents-heading"
              className="text-xs font-semibold tracking-[0.14em] text-subtle uppercase"
            >
              What the result will contain
            </h3>
            <div className="flex flex-wrap items-center gap-1.5" aria-label="Severity legend">
              <span className="text-xs text-subtle">Indicator severity:</span>
              <SeverityBadge severity="low" />
              <SeverityBadge severity="medium" />
              <SeverityBadge severity="high" />
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {RESULT_SECTIONS.map((section) => {
              const Icon = section.icon;
              return (
                <section
                  key={section.id}
                  aria-labelledby={section.id}
                  className="flex flex-col rounded-lg border border-border bg-surface-muted p-4"
                >
                  <div className="flex items-center gap-2">
                    <Icon
                      aria-hidden="true"
                      className="size-4 shrink-0 text-brand-700"
                    />
                    <h4
                      id={section.id}
                      className="text-sm font-semibold text-foreground"
                    >
                      {section.title}
                    </h4>
                  </div>
                  <p className="mt-2 text-sm leading-6 text-muted">
                    {section.description}
                  </p>

                  <dl className="mt-3 text-xs leading-5 text-subtle">
                    <dt className="font-medium text-muted">Contract fields</dt>
                    <dd className="mt-1">
                      <ul className="space-y-1">
                        {section.fields.map((field) => (
                          <li key={field}>
                            <code className="break-words rounded bg-surface px-1 py-0.5 font-mono text-[11px] text-muted">
                              {field}
                            </code>
                          </li>
                        ))}
                      </ul>
                    </dd>
                  </dl>

                  <p className="mt-3 rounded-md border border-border bg-surface px-3 py-2 text-xs leading-5 text-muted">
                    {section.empty}
                  </p>
                  <p className="mt-3 text-xs leading-5 text-subtle">
                    {section.note}
                  </p>
                </section>
              );
            })}
          </div>
        </section>

        <p className="rounded-md border border-border bg-surface px-4 py-3 text-xs leading-5 text-subtle">
          A detected indicator is not proof of fraud, manipulation or wrongdoing.
          Results describe the submitted content and its available evidence only;
          they do not assess the identity, intent or legal status of any person or
          organisation.
        </p>
      </CardContent>
    </Card>
  );
}
