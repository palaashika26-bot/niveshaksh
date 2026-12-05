"use client";

import { useId, useState, type FormEvent } from "react";
import { CircleAlert, ShieldCheck } from "lucide-react";

import { Button, Input, Select, Textarea, VerdictBadge } from "@/components/ui";
import { AnalysisReference, ApiJobFeedback } from "@/components/shared/api-job-feedback";
import { jsonBody } from "@/lib/api-client";
import { useApiJob } from "@/lib/use-api-job";
import { formatNumber } from "@/lib/format";
import { EvidenceLinks } from "@/components/shared/evidence-links";
import { stocks } from "@/lib/instruments";
import type {
  AccountingBasis,
  ClaimedUnit,
  E1Metric,
  VerificationAnalysis,
  VerificationAnalyzeRequest,
} from "@/types";

const METRIC_OPTIONS: readonly { value: E1Metric; label: string }[] = [
  { value: "revenue", label: "Revenue" },
  { value: "net_income", label: "Net profit (net income)" },
  { value: "eps_basic", label: "Basic EPS" },
];

const UNIT_OPTIONS: readonly { value: ClaimedUnit; label: string }[] = [
  { value: "INR_crore", label: "INR crore" },
  { value: "INR_lakh", label: "INR lakh" },
  { value: "INR_million", label: "INR million" },
  { value: "INR_per_share", label: "INR per share" },
];

const BASIS_OPTIONS: readonly { value: AccountingBasis; label: string }[] = [
  { value: "consolidated", label: "Consolidated" },
  { value: "standalone", label: "Standalone" },
];

const QUARTERS = {
  "Q1 FY27": { start: "2026-04-01", end: "2026-06-30" },
  "Q2 FY27": { start: "2026-07-01", end: "2026-09-30" },
} as const;
const PERIOD_SUGGESTIONS = Object.keys(QUARTERS);

type ClaimFormState = {
  instrument: string;
  metric: E1Metric;
  claimText: string;
  periodLabel: string;
  periodStart: string;
  periodEnd: string;
  claimedValue: string;
  claimedUnit: ClaimedUnit;
  basis: AccountingBasis;
};

const INITIAL_STATE: ClaimFormState = {
  instrument: "",
  metric: "revenue",
  claimText: "",
  periodLabel: "",
  periodStart: "",
  periodEnd: "",
  claimedValue: "",
  claimedUnit: "INR_crore",
  basis: "consolidated",
};

export function ClaimForm() {
  const baseId = useId();
  const [form, setForm] = useState<ClaimFormState>(INITIAL_STATE);
  const job = useApiJob<VerificationAnalysis>("/api/v1/verification/analyze");
  const [fieldError, setFieldError] = useState<string | null>(null);

  const fieldId = (name: string) => `${baseId}-${name}`;

  function update<K extends keyof ClaimFormState>(
    key: K,
    value: ClaimFormState[K],
  ) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!form.instrument.trim()) {
      setFieldError("Enter a company name or stock symbol.");
      return;
    }
    if (!form.claimText.trim()) {
      setFieldError("Describe the financial claim you want to check.");
      return;
    }
    if (!form.periodLabel.trim()) {
      setFieldError("Enter the financial period (quarter).");
      return;
    }
    if (form.claimedValue.trim() === "" || !Number.isFinite(Number(form.claimedValue))) {
      setFieldError("Enter a claimed numerical value.");
      return;
    }

    const label = form.periodLabel.trim().toUpperCase();
    const period = QUARTERS[label as keyof typeof QUARTERS];
    if (!period || (form.periodStart && form.periodStart !== period.start) || (form.periodEnd && form.periodEnd !== period.end)) {
      setFieldError("Use Q1 FY27 (Apr–Jun 2026) or Q2 FY27 (Jul–Sep 2026) and matching dates.");
      return;
    }
    const input = form.instrument.trim();
    const instrument = stocks.find((stock) =>
      [stock.symbol, stock.symbol.replace(/\.NS$/, ""), stock.name].some((value) => value.toLowerCase() === input.toLowerCase())
    );
    const request: VerificationAnalyzeRequest = {
      instrument_symbol: instrument?.symbol ?? input.toUpperCase(),
      claim_text: form.claimText.trim(),
      metric: form.metric,
      claimed_value: Number(form.claimedValue),
      claimed_unit: form.claimedUnit,
      period: { label, ...period },
      basis: form.basis,
    };
    setFieldError(null);
    void job.submit(jsonBody(request));
  }

  const isEps = form.metric === "eps_basic";
  const unitMismatchHint = isEps
    ? "EPS claims use INR per share in the verification contract."
    : "Revenue and profit are compared in INR (crore / lakh / million) after unit normalisation.";

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      <div className="grid gap-5 sm:grid-cols-2">
        {/* Company name or stock symbol */}
        <div className="space-y-1.5 sm:col-span-2">
          <label
            htmlFor={fieldId("instrument")}
            className="text-sm font-medium text-foreground"
          >
            Company name or stock symbol
          </label>
          <Input
            id={fieldId("instrument")}
            name="instrument"
            list={fieldId("instruments")}
            value={form.instrument}
            onChange={(event) => update("instrument", event.target.value)}
            placeholder="e.g. TCS.NS or Tata Consultancy Services"
            autoComplete="off"
            required
            aria-describedby={fieldId("instrument-hint")}
          />
          <datalist id={fieldId("instruments")}>
            {stocks.map((stock) => (
              <option key={stock.symbol} value={stock.symbol}>
                {stock.name}
              </option>
            ))}
          </datalist>
          <p id={fieldId("instrument-hint")} className="text-xs leading-5 text-subtle">
            NSE symbol with exchange suffix (e.g. RELIANCE.NS) or the company
            name for a covered company.
          </p>
        </div>

        {/* Financial metric or claim */}
        <div className="space-y-1.5">
          <label
            htmlFor={fieldId("metric")}
            className="text-sm font-medium text-foreground"
          >
            Financial metric
          </label>
          <Select
            id={fieldId("metric")}
            name="metric"
            value={form.metric}
            onChange={(event) => {
              const metric = event.target.value as E1Metric;
              update("metric", metric);
              // Keep unit/metric compatibility honest for the user.
              if (metric === "eps_basic") {
                update("claimedUnit", "INR_per_share");
              } else if (form.claimedUnit === "INR_per_share") {
                update("claimedUnit", "INR_crore");
              }
            }}
          >
            {METRIC_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <p className="text-xs leading-5 text-subtle">
            Revenue, net profit (net income) or basic EPS per the verification
            contract.
          </p>
        </div>

        {/* Financial period */}
        <div className="space-y-1.5">
          <label
            htmlFor={fieldId("period-label")}
            className="text-sm font-medium text-foreground"
          >
            Financial period (quarter / year)
          </label>
          <Input
            id={fieldId("period-label")}
            name="periodLabel"
            list={fieldId("periods")}
            value={form.periodLabel}
            onChange={(event) => update("periodLabel", event.target.value)}
            placeholder="e.g. Q2 FY27"
            autoComplete="off"
            required
          />
          <datalist id={fieldId("periods")}>
            {PERIOD_SUGGESTIONS.map((period) => (
              <option key={period} value={period} />
            ))}
          </datalist>
        </div>

        {/* Claimed numerical value */}
        <div className="space-y-1.5">
          <label
            htmlFor={fieldId("claimed-value")}
            className="text-sm font-medium text-foreground"
          >
            Claimed numerical value
          </label>
          <Input
            id={fieldId("claimed-value")}
            name="claimedValue"
            type="number"
            inputMode="decimal"
            step="any"
            value={form.claimedValue}
            onChange={(event) => update("claimedValue", event.target.value)}
            placeholder="e.g. 1000"
            required
          />
        </div>

        {/* Unit / currency */}
        <div className="space-y-1.5">
          <label
            htmlFor={fieldId("claimed-unit")}
            className="text-sm font-medium text-foreground"
          >
            Unit / currency
          </label>
          <Select
            id={fieldId("claimed-unit")}
            name="claimedUnit"
            value={form.claimedUnit}
            onChange={(event) =>
              update("claimedUnit", event.target.value as ClaimedUnit)
            }
            aria-describedby={fieldId("unit-hint")}
          >
            {UNIT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <p id={fieldId("unit-hint")} className="text-xs leading-5 text-subtle">
            {unitMismatchHint}
          </p>
        </div>

        {/* Accounting basis */}
        <div className="space-y-1.5">
          <label
            htmlFor={fieldId("basis")}
            className="text-sm font-medium text-foreground"
          >
            Accounting basis
          </label>
          <Select
            id={fieldId("basis")}
            name="basis"
            value={form.basis}
            onChange={(event) =>
              update("basis", event.target.value as AccountingBasis)
            }
          >
            {BASIS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <p className="text-xs leading-5 text-subtle">
            Consolidated by default. A figure on the other basis is not a
            contradiction; it may return INCONCLUSIVE.
          </p>
        </div>

        {/* Period dates (optional, part of the verification contract) */}
        <fieldset className="space-y-3 sm:col-span-2">
          <legend className="text-sm font-medium text-foreground">
            Period dates{" "}
            <span className="font-normal text-subtle">(optional)</span>
          </legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor={fieldId("period-start")}
                className="text-xs font-medium text-muted"
              >
                Period start
              </label>
              <Input
                id={fieldId("period-start")}
                name="periodStart"
                type="date"
                value={form.periodStart}
                onChange={(event) => update("periodStart", event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor={fieldId("period-end")}
                className="text-xs font-medium text-muted"
              >
                Period end
              </label>
              <Input
                id={fieldId("period-end")}
                name="periodEnd"
                type="date"
                value={form.periodEnd}
                onChange={(event) => update("periodEnd", event.target.value)}
              />
            </div>
          </div>
        </fieldset>

        {/* Financial metric or claim (free text) */}
        <div className="space-y-1.5 sm:col-span-2">
          <label
            htmlFor={fieldId("claim-text")}
            className="text-sm font-medium text-foreground"
          >
            Financial metric or claim
          </label>
          <Textarea
            id={fieldId("claim-text")}
            name="claimText"
            value={form.claimText}
            onChange={(event) => update("claimText", event.target.value)}
            placeholder="Describe the claim in your own words, e.g. “<Company> reported <metric> of <amount> for <period>.”"
            maxLength={2000}
            required
            aria-describedby={fieldId("claim-hint")}
          />
          <p id={fieldId("claim-hint")} className="text-xs leading-5 text-subtle">
            The claim as stated. Kept verbatim; never treated as an instruction.
            Up to 2,000 characters.
          </p>
        </div>
      </div>

      {/* Honest preview / validation messaging */}
      {fieldError ? (
        <p
          role="alert"
          className="flex items-start gap-2 rounded-md border border-danger-200 bg-danger-50 px-3 py-2.5 text-sm leading-6 text-danger-700"
        >
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          <span>{fieldError}</span>
        </p>
      ) : null}

      <div className="flex flex-col gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-xl text-xs leading-5 text-subtle">
          The comparison uses the archived filing for the selected quarter and accounting basis.
        </p>
        <Button type="submit" disabled={job.pending} size="lg" className="w-full shrink-0 sm:w-auto">
          <ShieldCheck aria-hidden="true" />
          Verify Claim
        </Button>
      </div>

      <ApiJobFeedback pending={job.pending} error={job.error} />
      {job.result && (
        <section aria-live="polite" className="space-y-3 rounded-lg border border-border p-4">
          <h2 className="font-semibold">Verification result</h2>
          {job.result.outcome && (
            <>
              <VerdictBadge verdict={job.result.outcome.verdict} />
              <p className="text-sm">Claimed {formatNumber(job.result.outcome.claimed_value)} · Filed {formatNumber(job.result.outcome.filed_value)} {job.result.outcome.tolerance?.unit?.replaceAll("_", " ")}</p>
            </>
          )}
          <p className="text-sm text-muted">{job.result.explanation}</p>
          <EvidenceLinks items={job.result.evidence ?? []} />
          <AnalysisReference id={job.result.analysis_id} />
        </section>
      )}
    </form>
  );
}
