/**
 * Shared API contract types from docs/02_API_CONTRACT.md.
 * These are types only — no backend connection exists in this phase.
 */

export type Verdict = "SUPPORTED" | "CONTRADICTED" | "INCONCLUSIVE";

export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export type EngineCode = "E1" | "E2" | "E3" | "E4";

export type Severity = "low" | "medium" | "high";

export type SourceTier = "T1" | "T2" | "T3" | "T4" | "T5";

export interface ApiMeta {
  request_id: string;
  generated_at: string;
  methodology_version: string;
  disclaimers: string[];
}

export interface ApiEnvelope<T> {
  data: T;
  meta: ApiMeta;
}

export interface ApiErrorDetail {
  field: string;
  issue: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: ApiErrorDetail[];
    request_id?: string;
  };
}

/** A number is always `{ value, unit }`; the frontend formats it for display. */
export interface MetricValue {
  value: number;
  unit: string;
  note?: string;
}

export interface Limitation {
  id: string;
  text: string;
}

export interface Assumption {
  id: string;
  text: string;
}

/* ------------------------------------------------------------------------- *
 * Engine 1 — Financial Information Credibility
 * Types for POST /api/v1/verification/analyze and
 * GET /api/v1/verification/{analysis_id} (docs/02_API_CONTRACT.md §D).
 * Types only; no backend connection exists in this phase.
 * ------------------------------------------------------------------------- */

/** `metric` enum for E1 (docs/02_API_CONTRACT.md §D.1). */
export type E1Metric = "revenue" | "net_income" | "eps_basic";

/** `claimed_unit` enum for E1. */
export type ClaimedUnit =
  | "INR_crore"
  | "INR_per_share"
  | "INR_lakh"
  | "INR_million";

/** `basis` enum for E1; `consolidated` is the default. */
export type AccountingBasis = "consolidated" | "standalone";

/** `doc_type` enum (docs/03_DATABASE_SCHEMA.md §2). */
export type DocumentType =
  | "financial_results"
  | "press_release"
  | "investor_presentation"
  | "earnings_transcript"
  | "annual_report"
  | "media_release"
  | "other";

/** `evidence_quality` label (docs/04_ENGINE_DESIGN.md §2.5). */
export type EvidenceQuality =
  | "direct_filed_match"
  | "filed_derived"
  | "alternative_basis"
  | "vendor_only"
  | "no_filing";

/** Evidence item attached to a verdict (docs/02_API_CONTRACT.md §D.2). */
export interface EvidenceItem {
  document_id: string;
  title: string;
  doc_type: DocumentType;
  /** `reporting_period`, e.g. "Q2 FY27 (Jul-Sep 2026)". */
  reporting_period?: string | null;
  publication_date?: string | null;
  page?: number | null;
  line_item?: string | null;
  snippet?: string | null;
  /** SHA-256 document hash; present when available. */
  sha256?: string | null;
  source_url?: string | null;
  source_tier?: SourceTier | null;
}

/** `outcome` block of a succeeded E1 analysis. */
export interface VerificationOutcome {
  verdict: Verdict;
  metric: E1Metric;
  claimed_value: number;
  filed_value?: number | null;
  difference?: number | null;
  difference_pct?: number | null;
  tolerance?: { absolute: number; unit: string; relative_pct?: number } | null;
  period_match?: boolean;
  basis_match?: boolean;
  evidence_quality?: EvidenceQuality | null;
  verification_path?: string | null;
}

/** `POST /api/v1/verification/analyze` request body (docs/02_API_CONTRACT.md §D.1). */
export interface VerificationAnalyzeRequest {
  claim_text: string;
  instrument_symbol: string;
  metric: E1Metric;
  claimed_value: number;
  claimed_unit: ClaimedUnit;
  period: { label: string; start: string; end: string };
  basis?: AccountingBasis;
  input_type?: "structured" | "free_text";
}

/** `GET /api/v1/verification/{analysis_id}` response body. */
export interface VerificationAnalysis {
  analysis_id: string;
  engine: "E1";
  status: JobStatus;
  methodology_version?: string;
  outcome?: VerificationOutcome | null;
  evidence?: EvidenceItem[];
  explanation?: string | null;
  limitations?: Limitation[];
  assumptions?: Assumption[];
  missing_data?: { code: string; what: string; why: string }[];
}

/* ------------------------------------------------------------------------- *
 * Engine 2 — Financial Claim and Influencer Analysis
 * Types for POST /api/v1/claims/analyze and GET /api/v1/claims/{analysis_id}
 * (docs/02_API_CONTRACT.md §E, docs/04_ENGINE_DESIGN.md §3).
 * Types only; no backend connection exists in this phase.
 * ------------------------------------------------------------------------- */

/** E2 input type (docs/02_API_CONTRACT.md §E.1). */
export type ClaimInputType = "text" | "screenshot" | "pdf";

/** E2 source context channel (docs/02_API_CONTRACT.md §E.1). */
export type ClaimSourceChannel =
  | "social_media"
  | "messaging_app"
  | "video"
  | "news"
  | "company_release"
  | "other";

/** `POST /api/v1/claims/analyze` JSON variant request body. */
export interface ClaimAnalyzeTextRequest {
  input_type: "text";
  text: string;
  source_context?: { channel?: ClaimSourceChannel; declared_date?: string };
  verify_numbers?: boolean;
}

/** Extracted entity from E2 (docs/02_API_CONTRACT.md §E.2). */
export interface ClaimExtractedEntity {
  text: string;
  type: string;
  span: [number, number];
}

/** E2 extraction block. */
export interface ClaimExtraction {
  input_type: ClaimInputType;
  text_source?: string;
  char_count?: number;
  claimed_entities?: ClaimExtractedEntity[];
}

/** Per-claim numeric verification status in E2 output. */
export interface ClaimVerification {
  status: string;
  reason?: string;
}

/** Extracted claim item (docs/02_API_CONTRACT.md §E.2). */
export interface ExtractedClaim {
  claim_id: string;
  claim_text: string;
  claim_category?: string;
  claimed_value?: number | null;
  claimed_unit?: string | null;
  claimed_period_months?: number | null;
  instrument_symbol?: string | null;
  verification?: ClaimVerification | null;
}

/** Deterministic risk indicator (docs/02_API_CONTRACT.md §E.2, §3.4). */
export interface ClaimRiskIndicator {
  code: string;
  severity: Severity;
  span?: [number, number];
  trigger_text?: string;
  rule_id?: string;
  explanation?: string;
}

/** Missing disclosure item. */
export interface ClaimMissingDisclosure {
  code: string;
  text: string;
}

/** `GET /api/v1/claims/{analysis_id}` response body. */
export interface ClaimAnalysis {
  analysis_id: string;
  engine: "E2";
  status: JobStatus;
  methodology_version?: string;
  extraction?: ClaimExtraction | null;
  claims?: ExtractedClaim[];
  risk_indicators?: ClaimRiskIndicator[];
  missing_disclosures?: ClaimMissingDisclosure[];
  numbers_checked?: unknown[];
  summary?: string | null;
  limitations?: Limitation[];
}

/* ------------------------------------------------------------------------- *
 * Engine 4 — Investor reports
 * Types for POST /api/v1/reports/generate and
 * GET /api/v1/reports/{report_id} (docs/02_API_CONTRACT.md §G,
 * docs/04_ENGINE_DESIGN.md §5). Types only; no backend connection exists.
 * ------------------------------------------------------------------------- */

/** Engines whose succeeded analyses may be referenced by a report. */
export type ReportEngine = "E1" | "E2" | "E3";

/** Documented report section ids (docs/02_API_CONTRACT.md §G.1, §G.2). */
export type ReportSectionId =
  | "summary"
  | "claim_assessment"
  | "historical_performance"
  | "risk"
  | "limitations"
  | "sources";

/** Documented report output format; PDF is future scope. */
export type ReportFormat = "html";

/** One analysis reference supplied to report generation. */
export interface ReportAnalysisRef {
  engine: ReportEngine;
  analysis_id: string;
}

/** `POST /api/v1/reports/generate` request body. */
export interface ReportGenerateRequest {
  title?: string;
  analysis_refs: ReportAnalysisRef[];
  sections?: ReportSectionId[];
  format?: ReportFormat;
}

/** `POST /api/v1/reports/generate` accepted job response. */
export interface ReportGenerateAccepted {
  report_id: string;
  status: JobStatus;
  poll_url: string;
}

/** One rendered report section (docs/02_API_CONTRACT.md §G.2). */
export interface ReportSection {
  id: ReportSectionId;
  heading: string;
  body: string;
  verdict?: Verdict;
  facts_used?: string[];
  evidence_refs?: string[];
}

/** Filing source reference attached to a report. */
export interface ReportFilingSource {
  type: "filing";
  document_id: string;
  title: string;
  page?: number | null;
  sha256?: string | null;
  source_url?: string | null;
}

/** Vendor data source reference attached to a report. */
export interface ReportVendorSource {
  type: "vendor_data";
  tier: SourceTier;
  file: string;
  retrieved_at?: string | null;
}

export type ReportSource = ReportFilingSource | ReportVendorSource;

/** Numeric guard result; violations > 0 can never reach a client. */
export interface ReportNumericGuard {
  checked: boolean;
  violations: number;
}

/** `GET /api/v1/reports/{report_id}` response body (succeeded). */
export interface ReportResponse {
  report_id: string;
  status: JobStatus;
  title: string;
  generated_at: string;
  methodology_version: string;
  sections: ReportSection[];
  sources: ReportSource[];
  limitations: Limitation[];
  disclaimers: string[];
  numeric_guard?: ReportNumericGuard;
  render_url?: string;
}
