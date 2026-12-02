"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import {
  CircleAlert,
  FilePlus2,
  Plus,
  ShieldCheck,
  Trash2,
} from "lucide-react";

import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Select,
} from "@/components/ui";
import type { ReportEngine, ReportSectionId } from "@/types";

const UUID_V4 =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

const ENGINE_OPTIONS: readonly { value: ReportEngine; label: string }[] = [
  { value: "E1", label: "E1 · Financial verification" },
  { value: "E2", label: "E2 · Claim analysis" },
  { value: "E3", label: "E3 · Risk-return analysis" },
];

const SECTION_OPTIONS: readonly {
  id: ReportSectionId;
  label: string;
  description: string;
}[] = [
  {
    id: "summary",
    label: "Summary",
    description:
      "A short overview of what was checked, the verdict, the period analysed and the most important limitation.",
  },
  {
    id: "claim_assessment",
    label: "Claim assessment",
    description:
      "Claimed versus filed values, difference, tolerance and document/page evidence from referenced analyses.",
  },
  {
    id: "historical_performance",
    label: "Historical performance",
    description:
      "Total return, benchmark return and study window. Requires an Engine 3 analysis reference.",
  },
  {
    id: "risk",
    label: "Risk explanation",
    description:
      "Volatility, drawdown and VaR in plain language, including what they do not mean. Requires an Engine 3 reference.",
  },
  {
    id: "limitations",
    label: "Limitations",
    description:
      "What is uncertain: missing data, unverified sources and uncollected events.",
  },
  {
    id: "sources",
    label: "Sources",
    description:
      "Filing and vendor references with tier, hash prefix and retrieval date when supplied.",
  },
];

type ReferenceRow = {
  key: string;
  engine: ReportEngine;
  analysisId: string;
};

function getInitialReferences(): ReferenceRow[] {
  return [{ key: "ref-1", engine: "E1", analysisId: "" }];
}

export function ReportGenerateForm() {
  const baseId = useId();
  const nextRefId = useRef(2);
  const [title, setTitle] = useState("");
  const [references, setReferences] = useState<ReferenceRow[]>(getInitialReferences);
  const [sections, setSections] = useState<ReportSectionId[]>([
    "summary",
    "claim_assessment",
    "limitations",
    "sources",
  ]);
  const [attempted, setAttempted] = useState(false);
  const [fieldError, setFieldError] = useState<string | null>(null);

  const fieldId = (name: string) => `${baseId}-${name}`;

  function markDirty() {
    setAttempted(false);
    setFieldError(null);
  }

  function updateReference(
    key: string,
    patch: Partial<Pick<ReferenceRow, "engine" | "analysisId">>,
  ) {
    markDirty();
    setReferences((current) =>
      current.map((reference) =>
        reference.key === key ? { ...reference, ...patch } : reference,
      ),
    );
  }

  function addReference() {
    if (references.length >= 5) return;
    markDirty();
    setReferences((current) => [
      ...current,
      {
        key: `ref-${nextRefId.current++}`,
        engine: "E1",
        analysisId: "",
      },
    ]);
  }

  function removeReference(key: string) {
    if (references.length <= 1) return;
    markDirty();
    setReferences((current) =>
      current.filter((reference) => reference.key !== key),
    );
  }

  function toggleSection(id: ReportSectionId) {
    markDirty();
    setSections((current) =>
      current.includes(id)
        ? current.filter((section) => section !== id)
        : [...current, id],
    );
  }

  const includesPerformanceOrRisk =
    sections.includes("historical_performance") || sections.includes("risk");
  const hasEngine3Reference = references.some(
    (reference) => reference.engine === "E3",
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAttempted(true);
    setFieldError(null);

    const trimmedTitle = title.trim();
    if (
      trimmedTitle.length > 0 &&
      (trimmedTitle.length < 3 || trimmedTitle.length > 120)
    ) {
      setFieldError("A report title must be between 3 and 120 characters.");
      return;
    }

    if (references.length < 1 || references.length > 5) {
      setFieldError("A report must reference between 1 and 5 analyses.");
      return;
    }

    for (const [index, reference] of references.entries()) {
      if (!UUID_V4.test(reference.analysisId.trim())) {
        setFieldError(
          `Analysis reference ${index + 1} must be a valid UUIDv4 analysis ID.`,
        );
        return;
      }
    }

    const seen = new Set<string>();
    for (const reference of references) {
      const key = `${reference.engine}:${reference.analysisId.trim().toLowerCase()}`;
      if (seen.has(key)) {
        setFieldError(
          "Duplicate analysis references are not allowed. Remove the repeated engine and analysis ID.",
        );
        return;
      }
      seen.add(key);
    }

    if (sections.length === 0) {
      setFieldError("Select at least one report section.");
      return;
    }

    if (includesPerformanceOrRisk && !hasEngine3Reference) {
      setFieldError(
        "Historical performance and risk sections require a successful Engine 3 analysis reference. Add an E3 reference or clear those sections.",
      );
      return;
    }

    // Backend (Engine 4) is not connected: no report is generated.
  }

  return (
    <Card id="generate-report" aria-labelledby="generate-report-heading">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <FilePlus2 aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <CardTitle id="generate-report-heading">
                Generate a report
              </CardTitle>
              <CardDescription className="mt-1">
                Compose an investor report from stored analyses. Every
                reference must already be succeeded and owned by this session.
              </CardDescription>
            </div>
          </div>
          <Badge variant="warning" dot>
            Preview only
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="pt-5">
        <form onSubmit={handleSubmit} noValidate className="space-y-6">
          <div className="space-y-1.5">
            <label
              htmlFor={fieldId("title")}
              className="text-sm font-medium text-foreground"
            >
              Report title{" "}
              <span className="font-normal text-subtle">(optional)</span>
            </label>
            <Input
              id={fieldId("title")}
              name="title"
              value={title}
              onChange={(event) => {
                markDirty();
                setTitle(event.target.value);
              }}
              placeholder="e.g. TCS Q2 FY27 claim check"
              maxLength={120}
              autoComplete="off"
              aria-describedby={fieldId("title-hint")}
            />
            <p id={fieldId("title-hint")} className="text-xs leading-5 text-subtle">
              3–120 characters when supplied. The backend sanitises the title.
            </p>
          </div>

          <fieldset className="space-y-3">
            <legend className="text-sm font-medium text-foreground">
              Analysis references{" "}
              <span className="font-normal text-subtle">(1–5)</span>
            </legend>
            <p className="text-xs leading-5 text-subtle">
              Engine 4 accepts analysis IDs only. A company or instrument is
              not a report-generation input; it is carried by the referenced
              Engine 1, 2 or 3 analyses.
            </p>

            <div className="space-y-3">
              {references.map((reference, index) => (
                <div
                  key={reference.key}
                  className="grid gap-3 rounded-lg border border-border bg-surface-muted p-3 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)_auto] sm:items-end"
                >
                  <div className="space-y-1.5">
                    <label
                      htmlFor={fieldId(`engine-${reference.key}`)}
                      className="text-xs font-medium text-muted"
                    >
                      Engine
                    </label>
                    <Select
                      id={fieldId(`engine-${reference.key}`)}
                      name={`engine-${reference.key}`}
                      value={reference.engine}
                      onChange={(event) =>
                        updateReference(reference.key, {
                          engine: event.target.value as ReportEngine,
                        })
                      }
                    >
                      {ENGINE_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <label
                      htmlFor={fieldId(`analysis-${reference.key}`)}
                      className="text-xs font-medium text-muted"
                    >
                      Analysis ID (UUIDv4)
                    </label>
                    <Input
                      id={fieldId(`analysis-${reference.key}`)}
                      name={`analysis-${reference.key}`}
                      value={reference.analysisId}
                      onChange={(event) =>
                        updateReference(reference.key, {
                          analysisId: event.target.value,
                        })
                      }
                      placeholder="e.g. 6f1c2b7e-3a4d-4c1e-9f21-0b7d5c8a1e33"
                      autoComplete="off"
                      spellCheck={false}
                      className="font-mono text-xs"
                    />
                  </div>

                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => removeReference(reference.key)}
                    disabled={references.length <= 1}
                    aria-label={`Remove analysis reference ${index + 1}`}
                    title={`Remove analysis reference ${index + 1}`}
                  >
                    <Trash2 aria-hidden="true" />
                  </Button>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs leading-5 text-subtle">
                The contract rejects unknown, failed, duplicated or
                non-owned analyses before a report is created.
              </p>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={addReference}
                disabled={references.length >= 5}
              >
                <Plus aria-hidden="true" />
                Add reference
              </Button>
            </div>
          </fieldset>

          <fieldset className="space-y-3">
            <legend className="text-sm font-medium text-foreground">
              Report sections
            </legend>
            <div className="grid gap-3 md:grid-cols-2">
              {SECTION_OPTIONS.map((section) => {
                const checked = sections.includes(section.id);
                return (
                  <label
                    key={section.id}
                    className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors ${
                      checked
                        ? "border-brand-300 bg-brand-50"
                        : "border-border bg-surface hover:border-border-strong hover:bg-surface-muted"
                    }`}
                  >
                    <input
                      type="checkbox"
                      name={`section-${section.id}`}
                      checked={checked}
                      onChange={() => toggleSection(section.id)}
                      className="mt-1 size-4 accent-brand-700"
                    />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium text-foreground">
                        {section.label}
                      </span>
                      <span className="mt-1 block text-xs leading-5 text-muted">
                        {section.description}
                      </span>
                      <code className="mt-1.5 inline-block rounded bg-surface px-1.5 py-0.5 font-mono text-[10px] text-subtle">
                        {section.id}
                      </code>
                    </span>
                  </label>
                );
              })}
            </div>
            {includesPerformanceOrRisk && !hasEngine3Reference ? (
              <p className="flex items-start gap-2 rounded-md border border-warning-200 bg-warning-50 px-3 py-2 text-xs leading-5 text-warning-800">
                <CircleAlert
                  aria-hidden="true"
                  className="mt-0.5 size-3.5 shrink-0"
                />
                Historical performance and risk sections require an Engine 3
                analysis reference. Add an E3 reference, or clear those
                sections.
              </p>
            ) : null}
          </fieldset>

          <div className="grid gap-4 border-t border-border pt-5 md:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor={fieldId("format")}
                className="text-sm font-medium text-foreground"
              >
                Output format
              </label>
              <Select
                id={fieldId("format")}
                name="format"
                defaultValue="html"
                onChange={markDirty}
                aria-describedby={fieldId("format-hint")}
              >
                <option value="html">HTML (default)</option>
                <option value="pdf" disabled>
                  PDF (future scope)
                </option>
              </Select>
              <p id={fieldId("format-hint")} className="text-xs leading-5 text-subtle">
                The architecture uses server-rendered HTML with browser
                print-to-PDF. The API contract does not support PDF file
                generation.
              </p>
            </div>
            <div className="rounded-md border border-border bg-surface-muted px-3 py-2.5 text-xs leading-5 text-muted">
              <span className="font-medium text-foreground">
                Missing analyses are never filled in.
              </span>{" "}
              If a referenced analysis has not succeeded, the API rejects the
              request. A report section whose facts are missing must say the
              analysis is unavailable rather than invent a result.
            </div>
          </div>

          {fieldError ? (
            <p
              role="alert"
              className="flex items-start gap-2 rounded-md border border-danger-200 bg-danger-50 px-3 py-2.5 text-sm leading-6 text-danger-700"
            >
              <CircleAlert
                aria-hidden="true"
                className="mt-0.5 size-4 shrink-0"
              />
              <span>{fieldError}</span>
            </p>
          ) : null}

          <div className="flex flex-col gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="max-w-xl text-xs leading-5 text-subtle">
              No report is generated in this preview. With the backend
              disconnected, submitting only validates the documented request
              shape locally.
            </p>
            <Button type="submit" size="lg" className="w-full shrink-0 sm:w-auto">
              <ShieldCheck aria-hidden="true" />
              Generate Report
            </Button>
          </div>

          <div aria-live="polite" role="status">
            {attempted && !fieldError ? (
              <div className="rounded-md border border-warning-200 bg-warning-50 px-3 py-3 text-sm leading-6 text-warning-800">
                <p className="font-medium">Backend not connected.</p>
                <p className="mt-1">
                  No report was generated, no report ID was issued, no report
                  was stored and no PDF was created. When Engine 4 is
                  connected, this request would reference{" "}
                  {references.length} succeeded{" "}
                  {references.length === 1 ? "analysis" : "analyses"} and
                  request {sections.length}{" "}
                  {sections.length === 1 ? "section" : "sections"} in HTML.
                </p>
                <p className="mt-2 text-xs text-warning-700">
                  {title.trim()
                    ? `Local preview title: “${title.trim()}”.`
                    : "No title supplied; the backend would use its own title rule."}
                </p>
              </div>
            ) : null}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
