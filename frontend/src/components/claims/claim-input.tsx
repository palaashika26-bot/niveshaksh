"use client";

import { useId, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { CircleAlert, FileText, ImageIcon, ScanSearch, Upload, X } from "lucide-react";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Textarea } from "@/components/ui";
import { AnalysisReference, ApiJobFeedback } from "@/components/shared/api-job-feedback";
import { jsonBody } from "@/lib/api-client";
import { useApiJob } from "@/lib/use-api-job";
import { EvidenceLinks } from "@/components/shared/evidence-links";
import type { ClaimAnalysis, ClaimInputType } from "@/types";

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const IMAGE_TYPES = ["image/png", "image/jpeg"] as const;
const PDF_TYPE = "application/pdf";

type InputMode = ClaimInputType;

type SelectedFile = {
  file: File;
  name: string;
  size: number;
  type: string;
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(kb >= 100 ? 0 : 1)} KB`;
  return `${(kb / 1024).toFixed(2)} MB`;
}

function validateFile(file: File, mode: InputMode): string | null {
  if (file.size > MAX_FILE_BYTES) {
    return `File is too large (${formatBytes(file.size)}). Maximum size is 10 MB.`;
  }
  if (mode === "pdf") {
    if (file.type !== PDF_TYPE && !file.name.toLowerCase().endsWith(".pdf")) {
      return "Unsupported file type. Upload a PDF document.";
    }
    return null;
  }
  if (mode === "screenshot") {
    const allowed = IMAGE_TYPES.includes(file.type as (typeof IMAGE_TYPES)[number]);
    const ext = file.name.toLowerCase();
    if (!allowed && !ext.endsWith(".png") && !ext.endsWith(".jpg") && !ext.endsWith(".jpeg")) {
      return "Unsupported file type. Upload a PNG or JPEG image.";
    }
    return null;
  }
  return null;
}

const MODE_OPTIONS: Array<{ value: InputMode; label: string; description: string; icon: typeof FileText }> = [
  {
    value: "text",
    label: "Paste text",
    description: "Paste financial or investment-related text for review.",
    icon: FileText,
  },
  {
    value: "screenshot",
    label: "Upload image",
    description: "Upload a screenshot or image (PNG/JPEG, up to 10 MB).",
    icon: ImageIcon,
  },
  {
    value: "pdf",
    label: "Upload PDF",
    description: "Upload a PDF document (up to 10 MB, up to 40 pages).",
    icon: Upload,
  },
];

export function ClaimInput() {
  const baseId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [mode, setMode] = useState<InputMode>("text");
  const [text, setText] = useState("");
  const [selectedFile, setSelectedFile] = useState<SelectedFile | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const job = useApiJob<ClaimAnalysis>("/api/v1/claims/analyze");

  const fieldId = (name: string) => `${baseId}-${name}`;

  function handleModeChange(next: InputMode) {
    if (next === mode) return;
    setMode(next);
    setSelectedFile(null);
    setFieldError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    setFieldError(null);
    if (!file) return;
    const error = validateFile(file, mode);
    if (error) {
      setSelectedFile(null);
      setFieldError(error);
      event.target.value = "";
      return;
    }
    setSelectedFile({ file, name: file.name, size: file.size, type: file.type || "Unknown type" });
  }

  function removeFile() {
    setSelectedFile(null);
    setFieldError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFieldError(null);

    if (mode === "text") {
      const value = text.trim();
      if (value.length < 20) {
        setFieldError("Enter at least 20 characters of text to analyse.");
        return;
      }
      if (value.length > 20000) {
        setFieldError("Text exceeds the 20,000 character limit.");
        return;
      }
      void job.submit(jsonBody({ input_type: "text", text: value }));
      return;
    }

    if (!selectedFile) {
      setFieldError(mode === "pdf" ? "Select a PDF file to analyse." : "Select a PNG or JPEG image to analyse.");
      return;
    }

    const error = validateFile(selectedFile.file, mode);
    if (error) {
      setFieldError(error);
      return;
    }
    const body = new FormData();
    body.append("file", selectedFile.file);
    void job.submit({ body });
  }

  const accept = mode === "pdf" ? ".pdf,application/pdf" : "image/png,image/jpeg,.png,.jpg,.jpeg";

  return (
    <Card id="claim-input" aria-labelledby="claim-input-heading" className="scroll-mt-20">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-brand-100 bg-brand-50 text-brand-700">
              <ScanSearch aria-hidden="true" className="size-4" />
            </span>
            <div className="min-w-0">
              <CardTitle id="claim-input-heading">Analyse a claim</CardTitle>
              <CardDescription className="mt-1">
                Submit text, an image, or a PDF for claim extraction and evidence checks.
              </CardDescription>
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent className="pt-5">
        <form onSubmit={handleSubmit} noValidate className="space-y-6">
          <fieldset className="space-y-3">
            <legend className="text-sm font-medium text-foreground">Input type</legend>
            <div className="grid gap-3 md:grid-cols-3">
              {MODE_OPTIONS.map((option) => {
                const Icon = option.icon;
                const active = mode === option.value;
                return (
                  <label
                    key={option.value}
                    className={`flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition-colors ${
                      active
                        ? "border-brand-300 bg-brand-50"
                        : "border-border bg-surface hover:border-border-strong hover:bg-surface-muted"
                    }`}
                  >
                    <input
                      type="radio"
                      name={`${baseId}-mode`}
                      value={option.value}
                      checked={active}
                      onChange={() => handleModeChange(option.value)}
                      className="mt-1 size-4 accent-brand-700"
                    />
                    <span className="min-w-0">
                      <span className="flex items-center gap-2 text-sm font-medium text-foreground">
                        <Icon aria-hidden="true" className="size-4 text-brand-700" />
                        {option.label}
                      </span>
                      <span className="mt-1 block text-xs leading-5 text-muted">{option.description}</span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          {mode === "text" ? (
            <div className="space-y-1.5">
              <label htmlFor={fieldId("text")} className="text-sm font-medium text-foreground">
                Financial or investment-related text
              </label>
              <Textarea
                id={fieldId("text")}
                name="text"
                value={text}
                onChange={(e) => { setText(e.target.value); setFieldError(null); }}
                placeholder="Paste the claim, message, post, or promotional content you want to examine..."
                maxLength={20000}
                aria-describedby={fieldId("text-hint")}
                className="min-h-[10rem]"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs leading-5 text-subtle">
                <p id={fieldId("text-hint")}>20 to 20,000 characters.</p>
                <span className="tabular">{text.trim().length.toLocaleString()} / 20,000</span>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <label htmlFor={fieldId("file")} className="text-sm font-medium text-foreground">
                {mode === "pdf" ? "PDF document" : "Screenshot or image"}
              </label>
              <input
                ref={fileInputRef}
                id={fieldId("file")}
                name="file"
                type="file"
                accept={accept}
                onChange={handleFileChange}
                className="block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-sm text-foreground file:mr-3 file:rounded file:border-0 file:bg-brand-50 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-brand-800 hover:file:bg-brand-100"
                aria-describedby={fieldId("file-hint")}
              />
              <p id={fieldId("file-hint")} className="text-xs leading-5 text-subtle">
                {mode === "pdf"
                  ? "PDF only, up to 10 MB and 40 pages per API contract."
                  : "PNG or JPEG only, up to 10 MB per API contract."}
              </p>

              {selectedFile ? (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border bg-surface-muted px-3 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-foreground">{selectedFile.name}</p>
                    <p className="text-xs leading-5 text-muted">
                      {formatBytes(selectedFile.size)}
                      {selectedFile.type ? ` · ${selectedFile.type}` : ""}
                    </p>
                  </div>
                  <Button type="button" variant="ghost" size="sm" onClick={removeFile} aria-label={`Remove ${selectedFile.name}`}>
                    <X aria-hidden="true" />
                    Remove
                  </Button>
                </div>
              ) : null}
            </div>
          )}

          {fieldError ? (
            <p role="alert" className="flex items-start gap-2 rounded-md border border-danger-200 bg-danger-50 px-3 py-2.5 text-sm leading-6 text-danger-700">
              <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
              <span>{fieldError}</span>
            </p>
          ) : null}

          <div className="flex flex-col gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="max-w-xl text-xs leading-5 text-subtle">
              Submit material you have permission to analyse. The API extracts claims from text or uploaded files.
            </p>
            <Button type="submit" disabled={job.pending} size="lg" className="w-full shrink-0 sm:w-auto">
              <ScanSearch aria-hidden="true" />
              Analyse Claim
            </Button>
          </div>

          <ApiJobFeedback pending={job.pending} error={job.error} />
          {job.result && (
            <section aria-live="polite" className="space-y-4 rounded-lg border border-border p-4">
              <h2 className="font-semibold">Claim analysis</h2>
              <p className="text-sm text-muted">{job.result.summary}</p>
              <ul className="space-y-3 text-sm">
                {job.result.claims?.map((claim) => (
                  <li key={claim.claim_id}>
                    <p>{claim.claim_text}</p>
                    <p className="text-muted">{claim.verification?.status} {claim.verification?.reason}</p>
                  </li>
                ))}
              </ul>
              <ul className="space-y-2 text-sm text-muted">
                {job.result.risk_indicators?.map((indicator, index) => (
                  <li key={`${indicator.code}-${index}`}>{indicator.severity} · {indicator.explanation ?? indicator.code}</li>
                ))}
                {job.result.missing_disclosures?.map((item, index) => (
                  <li key={`${item.code}-${index}`}>{item.text}</li>
                ))}
              </ul>
              <EvidenceLinks items={job.result.numbers_checked?.flatMap((check) => check.evidence ?? []) ?? []} />
              <AnalysisReference id={job.result.analysis_id} />
            </section>
          )}
        </form>
      </CardContent>
    </Card>
  );
}
