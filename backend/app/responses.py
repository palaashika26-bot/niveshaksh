"""Response fields shared by the MVP contract and the frontend."""

from datetime import date, datetime
from typing import Generic, Literal, NotRequired, TypedDict, TypeVar
from uuid import UUID

from pydantic import BaseModel, JsonValue

Tier = Literal["T1", "T2", "T3", "T4", "T5"]
Engine = Literal["E1", "E2", "E3", "E4"]
Verdict = Literal["SUPPORTED", "CONTRADICTED", "INCONCLUSIVE"]
AnomalyTest = Literal["return_3sigma", "volume_spike_3sigma_60d", "range_outlier_3sigma"]
Classification = Literal["explained_by_disclosure", "explained_by_corporate_action", "unexplained", "n_a"]
DocumentType = Literal["financial_results", "press_release", "investor_presentation",
                       "earnings_transcript", "annual_report", "media_release", "other"]
T = TypeVar("T")


class ErrorDetail(TypedDict):
    field: str
    issue: str


class ErrorData(TypedDict):
    code: str
    message: str
    details: list[ErrorDetail]
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorData


def errors(*statuses: int) -> dict:
    responses = {status: {"model": ErrorEnvelope} for status in statuses}
    responses["4XX"] = {"model": ErrorEnvelope}
    if 429 in responses:
        responses[429]["headers"] = {
            "Retry-After": {"schema": {"type": "integer", "minimum": 1}}
        }
    return responses


class Page(TypedDict, Generic[T]):
    items: list[T]
    count: int


class Note(TypedDict):
    id: str
    text: str


class Coverage(TypedDict):
    start: date | None
    end: date | None
    bars: int


class Dataset(TypedDict):
    window_start: date
    window_end: date
    instruments: int
    funds: int
    documents: int
    anomaly_flags: int
    reconciliation_rows: int
    methodology_version: str


class EngineState(TypedDict):
    id: Engine
    state: Literal["ready", "degraded"]
    note: str | None


class SystemStatus(TypedDict):
    dataset: Dataset
    engines: list[EngineState]
    known_limitations: list[str]


class InstrumentIdentity(TypedDict):
    symbol: str
    name: str
    instrument_type: Literal["stock", "index"]
    currency: str


class InstrumentSummary(InstrumentIdentity):
    coverage_start: date | None
    coverage_end: date | None
    bars: int
    dividends_in_window: int
    sources: list[str]


class CorporateAction(TypedDict):
    type: Literal["cash_dividend", "split", "bonus"]
    amount_per_share: float
    ex_date: date
    source_tier: Tier


class Source(TypedDict):
    data_source_id: int
    name: str
    tier: Tier
    retrieved_at: datetime | None


class InstrumentDetail(InstrumentIdentity):
    benchmark_symbol: str | None
    coverage: Coverage
    price_basis: str
    corporate_actions: list[CorporateAction]
    data_quality_issues: list[str]
    source: Source | None


class MarketPoint(TypedDict):
    date: date
    open: NotRequired[float]
    high: NotRequired[float]
    low: NotRequired[float]
    close: NotRequired[float]
    volume: NotRequired[int]
    dividend: NotRequired[float]
    ret_tr_simple: NotRequired[float | None]
    ret_tr_log: NotRequired[float | None]
    tr_index: NotRequired[float | None]
    range_pct: NotRequired[float | None]


class Adjustment(TypedDict):
    dividends_applied: bool
    splits_in_window: int
    basis: str


class MarketHistory(TypedDict):
    symbol: str
    currency: str
    adjustment: Adjustment
    series: list[MarketPoint]
    count: int
    source_file: str | None


class Metric(TypedDict):
    value: float | None
    unit: str
    note: NotRequired[str]
    risk_free_rate: NotRequired[float]
    benchmark: NotRequired[str]
    benchmark_type: NotRequired[str]
    peak_date: NotRequired[date | None]
    trough_date: NotRequired[date | None]
    direction: NotRequired[str]


class MetricSource(TypedDict):
    data_source_id: int
    tier: Tier
    file: str


class RiskPeriod(TypedDict):
    start: date
    end: date
    n_returns: int
    trading_days_per_year: NotRequired[int]


class MarketMetrics(TypedDict):
    symbol: str
    period: RiskPeriod
    metrics: dict[str, Metric]
    assumptions: list[Note]
    limitations: list[Note]
    provenance: list[MetricSource]


class FundSummary(TypedDict):
    fund_id: str
    name: str
    category: str
    plan: str
    option: str
    nav_start_date: date | None
    nav_end_date: date | None
    nav_points: int
    benchmark: str | None
    benchmark_note: str


class NavPoint(TypedDict):
    date: date
    nav: float


class NavProvenance(TypedDict):
    primary_source: str | None
    history_source: str | None
    reconciliation: str | None
    tier: str | None


class FundNav(TypedDict):
    fund_id: str
    currency: str
    units: str
    series: list[NavPoint]
    count: int
    provenance: NavProvenance


class FundPeriod(TypedDict):
    start: date
    end: date
    common_days: int


class FundMetrics(TypedDict):
    fund_id: str
    name: str
    period: FundPeriod
    metrics: dict[str, Metric]
    limitations: list[Note]


class AnalysisAccepted(TypedDict):
    analysis_id: UUID
    engine: Literal["E1", "E2", "E3"]
    status: Literal["queued"]
    poll_url: str
    estimated_seconds: NotRequired[int]
    upload_id: NotRequired[UUID]


class AnalysisIdentity(TypedDict):
    analysis_id: UUID
    status: Literal["queued", "running", "succeeded"]
    methodology_version: str


class Tolerance(TypedDict):
    absolute: float
    unit: str
    relative_pct: NotRequired[float]


class VerificationOutcome(TypedDict):
    verdict: Verdict
    metric: Literal["revenue", "net_income", "eps_basic"]
    claimed_value: float
    claimed_unit: NotRequired[str]
    filed_value: NotRequired[float | None]
    difference: NotRequired[float | None]
    difference_pct: NotRequired[float | None]
    tolerance: NotRequired[Tolerance | None]
    period_match: NotRequired[bool]
    basis_match: NotRequired[bool]
    evidence_quality: NotRequired[Literal["direct_filed_match", "filed_derived", "alternative_basis",
                                         "vendor_only", "no_filing"] | None]
    verification_path: NotRequired[str | None]


class EvidenceItem(TypedDict):
    document_id: UUID
    title: str
    doc_type: DocumentType
    reporting_period: NotRequired[str | None]
    publication_date: NotRequired[date | None]
    page: NotRequired[int | None]
    line_item: NotRequired[str | None]
    location: NotRequired[str | None]
    snippet: NotRequired[str | None]
    sha256: NotRequired[str | None]
    source_url: NotRequired[str | None]
    source_tier: NotRequired[Tier | None]


class MissingData(TypedDict):
    code: str
    what: str
    why: str


class VendorMetric(TypedDict):
    value: float
    unit: str
    source_file: str
    source_row: int
    source_column: str
    source_tier: Literal["T3"]


class RelatedFiling(TypedDict):
    value: float
    unit: str
    basis: str
    variant: str
    line_item: str
    evidence: EvidenceItem


class VerificationAnalysis(AnalysisIdentity):
    engine: Literal["E1"]
    input_hash: str
    outcome: NotRequired[VerificationOutcome | None]
    evidence: NotRequired[list[EvidenceItem]]
    explanation: NotRequired[str | None]
    limitations: NotRequired[list[Note]]
    assumptions: NotRequired[list[Note]]
    missing_data: NotRequired[list[MissingData]]
    vendor_context: NotRequired[VendorMetric | None]
    related_filings: NotRequired[list[RelatedFiling]]


class ClaimEntity(TypedDict):
    text: str
    type: str
    span: tuple[int, int]


class ClaimExtraction(TypedDict):
    input_type: Literal["text", "screenshot", "pdf"]
    text_source: NotRequired[str]
    char_count: NotRequired[int]
    claimed_entities: NotRequired[list[ClaimEntity]]


class ClaimVerification(TypedDict):
    status: str
    reason: NotRequired[str]


class ExtractedClaim(TypedDict):
    claim_id: str
    claim_text: str
    claim_category: NotRequired[str]
    claimed_value: NotRequired[float | None]
    claimed_unit: NotRequired[str | None]
    claimed_period_months: NotRequired[int | None]
    instrument_symbol: NotRequired[str | None]
    verification: NotRequired[ClaimVerification | None]


class RiskIndicator(TypedDict):
    code: str
    severity: Literal["low", "medium", "high"]
    span: NotRequired[tuple[int, int]]
    trigger_text: NotRequired[str]
    rule_id: NotRequired[str]
    explanation: NotRequired[str]


class MissingDisclosure(TypedDict):
    code: str
    text: str


class ClaimAnalysis(AnalysisIdentity):
    engine: Literal["E2"]
    extraction: NotRequired[ClaimExtraction | None]
    claims: NotRequired[list[ExtractedClaim]]
    risk_indicators: NotRequired[list[RiskIndicator]]
    missing_disclosures: NotRequired[list[MissingDisclosure]]
    numbers_checked: NotRequired[list[JsonValue]]
    summary: NotRequired[str | None]
    limitations: NotRequired[list[Note]]


class AnomalySummary(TypedDict):
    count: int
    by_test: dict[str, int]
    items_url: str


class EventStudy(TypedDict):
    events: int
    windows: list[str]
    items: list[dict[str, JsonValue]]


class RiskAnalysis(AnalysisIdentity):
    engine: Literal["E3"]
    period: NotRequired[RiskPeriod]
    metrics: NotRequired[dict[str, float | None]]
    anomalies: NotRequired[AnomalySummary]
    event_study: NotRequired[EventStudy]
    assumptions: NotRequired[list[Note]]
    limitations: NotRequired[list[Note]]
    provenance: NotRequired[list[MetricSource]]


class AnomalySource(TypedDict):
    source_file: str
    source_row: int


class Anomaly(TypedDict):
    anomaly_id: int
    symbol: str
    date: date
    test: AnomalyTest
    value: float
    z_score: float
    classification: Classification
    explanation: str | None
    disclosure_ref: str | None
    ex_date_ref: str | None
    data_quality_note: str | None
    provenance: AnomalySource


class AnomalyPage(Page[Anomaly]):
    classification_totals: dict[Classification, int]


class ReportAccepted(TypedDict):
    report_id: UUID
    status: Literal["queued"]
    poll_url: str


class ReportSection(TypedDict):
    id: Literal["summary", "claim_assessment", "historical_performance", "risk", "limitations", "sources"]
    heading: str
    body: str
    verdict: NotRequired[Verdict]
    facts_used: NotRequired[list[str]]
    evidence_refs: NotRequired[list[str]]


class FilingSource(TypedDict):
    type: Literal["filing"]
    document_id: UUID
    title: str
    page: NotRequired[int | None]
    sha256: NotRequired[str | None]
    source_url: NotRequired[str | None]


class VendorSource(TypedDict):
    type: Literal["vendor_data"]
    tier: Tier
    file: str
    retrieved_at: NotRequired[datetime | None]


class NumericGuard(TypedDict):
    checked: Literal[True]
    violations: Literal[0]


class ReportIdentity(TypedDict):
    report_id: UUID
    title: str
    methodology_version: str
    disclaimers: list[str]


class PendingReport(ReportIdentity):
    status: Literal["queued", "running"]
    generated_at: None


class CompletedReport(ReportIdentity):
    status: Literal["succeeded"]
    generated_at: datetime
    sections: list[ReportSection]
    sources: list[FilingSource | VendorSource]
    limitations: list[Note]
    numeric_guard: NumericGuard
    render_url: str


ReportAnalysis = PendingReport | CompletedReport
