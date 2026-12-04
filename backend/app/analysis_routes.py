"""Asynchronous analysis and report endpoints: POST returns 202, GET polls the job."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from typing import Annotated, Literal, get_args
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import Connection, Row
from starlette.datastructures import FormData, UploadFile

from . import engines
from .api_models import (
    CONTENT_ONLY, DATASET_END, DATASET_START, HISTORICAL, METHODOLOGY_VERSION, NOT_ADVICE,
    ApiEnvelope, ClaimTextInput, CleanText, JobStatus, ReportAnalysisRef, ReportOutput, SourceContext,
    check_range, envelope,
)
from .database import DatabaseConnection
from .errors import ApiError
from .jobs import JobFailure, analysis_results, create_job, find_reusable_analysis, read_job, reports, run_job
from .read_routes import require_instrument, unavailable
from .responses import AnalysisAccepted, ClaimAnalysis, ReportAccepted, ReportAnalysis, RiskAnalysis, VerificationAnalysis, errors
from .sessions import get_or_create_session, require_owner, require_session
from .uploads import ValidatedUpload, validate_upload


router = APIRouter()
NewOrExistingSession = Annotated[UUID, Depends(get_or_create_session)]
ExistingSession = Annotated[UUID, Depends(require_session)]

E1_METRICS = ("revenue", "net_income", "eps_basic")
QUARTERS = {"Q1 FY27": (date(2026, 4, 1), date(2026, 6, 30)), "Q2 FY27": (date(2026, 7, 1), date(2026, 9, 30))}
RiskInclude = Literal["returns", "volatility", "sharpe", "beta", "drawdown", "var", "anomalies", "event_study"]
ReportSection = Literal["summary", "claim_assessment", "historical_performance", "risk", "limitations", "sources"]
POLL_ERRORS = errors(400, 401, 403, 404, 422, 429, 500, 502, 503, 504)


def invalid(field: str, issue: str, status: int = 400) -> ApiError:
    return ApiError(status, "VALIDATION_ERROR", "The request contains invalid fields.",
                    details=[{"field": field, "issue": issue}])


def validated[Model: BaseModel](model: type[Model], data: object) -> Model:
    try:
        return model.model_validate(data)
    except ValidationError as error:
        raise RequestValidationError(
            [{**item, "loc": ("body", *item["loc"])} for item in error.errors(include_context=False)]
        ) from None


def input_hash(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + sha256(canonical.encode("utf-8")).hexdigest()


def queue_analysis(
    connection: Connection, request: Request, background: BackgroundTasks, session_id: UUID,
    engine_code: str, analysis_type: str, work_name: str, job_input: dict, poll_path: str,
    store_input: Callable[[], UUID] | None = None,
) -> dict:
    settings = request.app.state.settings
    fingerprint = input_hash(
        {"input": job_input, "provider": settings.llm_provider, "model": settings.llm_model.strip()}
        if engine_code == "E2" else job_input
    )
    existing = find_reusable_analysis(
        connection, session_id, engine_code, analysis_type, fingerprint, METHODOLOGY_VERSION,
    )
    if existing is None:
        if store_input is not None:
            job_input = {**job_input, "upload_id": str(store_input())}
        job_id = create_job(
            connection, analysis_results, session_id=session_id, engine=engine_code, analysis_type=analysis_type,
            input_hash=fingerprint, input_refs=job_input, methodology_version=METHODOLOGY_VERSION,
        )
    else:
        job_id, job_input = existing.id, existing.input_refs
    database_engine = request.app.state.database_engine

    async def work() -> dict:
        engine_function = getattr(engines, work_name)
        if engine_function is None:
            raise JobFailure("DATA_UNAVAILABLE", engines.unavailable_message(work_name))
        if engine_code == "E2":
            return await engine_function(database_engine, job_input, settings=settings, session_id=session_id)
        return {"output": await engine_function(database_engine, job_input)}

    # DatabaseConnection commits when the handler returns, before the task starts.
    if existing is None or existing.status == JobStatus.QUEUED:
        background.add_task(run_job, database_engine, analysis_results, job_id, work)
    data = {"analysis_id": job_id, "engine": engine_code, "status": JobStatus.QUEUED,
            "poll_url": f"/api/v1/{poll_path}/{job_id}"}
    if store_input is not None:
        data["upload_id"] = job_input["upload_id"]
    return data


def analysis_data(connection: Connection, analysis_id: UUID, session_id: UUID, engine_code: str) -> dict:
    row = read_job(connection, analysis_results, analysis_id, session_id, expected_engine=engine_code)
    output = row.output or {} if row.status == JobStatus.SUCCEEDED else {}
    data = {
        **output,
        "analysis_id": row.id, "engine": row.engine, "status": row.status,
        "methodology_version": row.methodology_version,
    }
    if engine_code == "E1":
        data["input_hash"] = row.input_hash
    return data


# --- Engine 1: verification -------------------------------------------------------


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[CleanText, Field(min_length=1, max_length=40)]
    start: date
    end: date


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_text: Annotated[CleanText, Field(min_length=5, max_length=2_000)]
    instrument_symbol: Annotated[str, Field(min_length=1, max_length=32)]
    metric: Annotated[str, Field(min_length=1, max_length=40)]
    claimed_value: Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]
    claimed_unit: Literal["INR_crore", "INR_per_share", "INR_lakh", "INR_million"]
    period: Period
    basis: Literal["consolidated", "standalone"] = "consolidated"
    input_type: Literal["structured", "free_text"] = "structured"


@router.post("/verification/analyze", status_code=202, response_model=ApiEnvelope[AnalysisAccepted],
             responses=errors(400, 401, 404, 422, 429, 500, 503))
def analyze_verification(
    body: VerificationRequest, request: Request, background: BackgroundTasks,
    session_id: NewOrExistingSession, connection: DatabaseConnection,
) -> dict:
    if body.metric not in E1_METRICS:
        raise ApiError(422, "UNSUPPORTED_METRIC", f"Use one of the verified metrics: {', '.join(E1_METRICS)}.")
    if (body.metric == "eps_basic") != (body.claimed_unit == "INR_per_share"):
        raise invalid("claimed_unit", "must be INR_per_share for eps_basic and a currency amount otherwise")
    if QUARTERS.get(body.period.label.upper()) != (body.period.start, body.period.end):
        raise invalid("period", "must be Q1 FY27 (2026-04-01 to 2026-06-30) or Q2 FY27 (2026-07-01 to 2026-09-30)")
    if require_instrument(connection, body.instrument_symbol)["instrument_type"] != "stock":
        raise invalid("instrument_symbol", "must be a covered stock")

    data = queue_analysis(connection, request, background, session_id, "E1", "claim_verification",
                          "verify_claim", body.model_dump(mode="json"), "verification")
    return envelope(request, {**data, "estimated_seconds": 2}, NOT_ADVICE)


@router.get("/verification/{analysis_id}", response_model=ApiEnvelope[VerificationAnalysis], responses=POLL_ERRORS)
def get_verification(
    analysis_id: UUID, request: Request, session_id: ExistingSession, connection: DatabaseConnection,
) -> dict:
    return envelope(request, analysis_data(connection, analysis_id, session_id, "E1"), NOT_ADVICE)


# --- Engine 2: claim analysis -----------------------------------------------------


@dataclass(frozen=True)
class ClaimInput:
    text: ClaimTextInput | None
    upload: ValidatedUpload | None
    source_context: SourceContext | None
    verify_numbers: bool


async def parse_claim_input(request: Request) -> ClaimInput:
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type == "application/json":
        try:
            body = await request.json()
        except ValueError:
            raise ApiError(400, "VALIDATION_ERROR", "The request body must be valid JSON.") from None
        claim = validated(ClaimTextInput, body)
        return ClaimInput(claim, None, claim.source_context, claim.verify_numbers)

    if content_type != "multipart/form-data":
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Send application/json or multipart/form-data.")
    async with request.form(max_files=1, max_fields=3) as form:
        return await parse_claim_form(form, request.app.state.settings.max_upload_bytes)


async def parse_claim_form(form: FormData, max_file_bytes: int) -> ClaimInput:
    unknown = set(form) - {"file", "text", "source_context", "verify_numbers"}
    if unknown:
        raise invalid(sorted(unknown)[0], "is not a recognised field")
    if any(len(form.getlist(field)) > 1 for field in form):
        raise invalid("body", "must not repeat form fields")
    file, claim_text = form.get("file"), form.get("text")
    if (file is None) == (claim_text is None):
        raise invalid("file", "supply exactly one of file or text")
    if file is not None and not isinstance(file, UploadFile):
        raise invalid("file", "must be a file upload")
    if claim_text is not None and not isinstance(claim_text, str):
        raise invalid("text", "must be a text field")

    fields: dict = {}
    if (raw_context := form.get("source_context")) is not None:
        try:
            fields["source_context"] = json.loads(str(raw_context))
        except ValueError:
            raise invalid("source_context", "must be a JSON object") from None
    if (raw_verify := form.get("verify_numbers")) is not None:
        if str(raw_verify).lower() not in {"true", "false"}:
            raise invalid("verify_numbers", "must be true or false")
        fields["verify_numbers"] = str(raw_verify).lower() == "true"

    if claim_text is not None:
        claim = validated(ClaimTextInput, {"text": str(claim_text), **fields})
        return ClaimInput(claim, None, claim.source_context, claim.verify_numbers)
    # Validate the options with a placeholder text so they share the JSON variant's rules.
    options = validated(ClaimTextInput, {"text": "x" * 20, **fields})
    upload = await validate_upload(file, max_file_bytes)
    return ClaimInput(None, upload, options.source_context, options.verify_numbers)


CLAIM_JSON = ClaimTextInput.model_json_schema()
CLAIM_JSON["properties"]["source_context"]["anyOf"][0] = SourceContext.model_json_schema()
CLAIM_JSON.pop("$defs", None)
CLAIM_MULTIPART = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "file": {"type": "string", "format": "binary"},
        "text": {"type": "string", "minLength": 20, "maxLength": 20_000},
        "source_context": {"type": "string", "description": "JSON-encoded source context"},
        "verify_numbers": {"type": "boolean", "default": True},
    },
    "oneOf": [{"required": ["file"]}, {"required": ["text"]}],
}


@router.post("/claims/analyze", status_code=202, response_model=ApiEnvelope[AnalysisAccepted],
             responses=errors(400, 401, 413, 415, 422, 429, 500, 502, 503, 504),
             openapi_extra={"requestBody": {"required": True, "content": {
                 "application/json": {"schema": CLAIM_JSON},
                 "multipart/form-data": {"schema": CLAIM_MULTIPART},
             }}})
def analyze_claims(
    claim: Annotated[ClaimInput, Depends(parse_claim_input)], request: Request, background: BackgroundTasks,
    session_id: NewOrExistingSession, connection: DatabaseConnection,
) -> dict:
    if claim.text is not None:
        content = claim.text.text.encode("utf-8")
        values = {"kind": "text", "filename": None, "mime": "text/plain; charset=utf-8", "size": len(content),
                  "sha": sha256(content).hexdigest(), "content": None, "text": claim.text.text,
                  "text_source": "user_text", "pages": None}
    else:
        upload = claim.upload
        values = {"kind": upload.kind, "filename": upload.original_filename, "mime": upload.mime_type,
                  "size": len(upload.content), "sha": upload.sha256, "content": upload.content, "text": None,
                  "text_source": None, "pages": upload.page_count}
    def store_input() -> UUID:
        return connection.execute(text("""
            INSERT INTO uploaded_content (session_id, kind, original_filename, mime_type, size_bytes, sha256,
                                          content, extracted_text, text_source, page_count)
            VALUES (:session_id, :kind, :filename, :mime, :size, :sha, :content, :text,
                    CAST(:text_source AS text_source), :pages)
            RETURNING id
        """), {"session_id": session_id, **values}).scalar_one()

    job_input = {
        "input_type": values["kind"],
        "content_sha256": values["sha"],
        "source_context": claim.source_context.model_dump(mode="json") if claim.source_context else None,
        "verify_numbers": claim.verify_numbers,
    }
    data = queue_analysis(connection, request, background, session_id, "E2", "claim_analysis",
                          "analyze_claim", job_input, "claims", store_input=store_input)
    return envelope(request, {**data, "estimated_seconds": 12}, NOT_ADVICE, CONTENT_ONLY)


@router.get("/claims/{analysis_id}", response_model=ApiEnvelope[ClaimAnalysis], responses=POLL_ERRORS)
def get_claims(analysis_id: UUID, request: Request, session_id: ExistingSession, connection: DatabaseConnection) -> dict:
    return envelope(request, analysis_data(connection, analysis_id, session_id, "E2"), NOT_ADVICE, CONTENT_ONLY)


# --- Engine 3: risk analysis ------------------------------------------------------


class EventWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pre: Annotated[int, Field(ge=1, le=20)] = 5
    post: Annotated[int, Field(ge=1, le=20)] = 5


class RiskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_symbol: Annotated[str, Field(min_length=1, max_length=32)]
    start: Annotated[date, Field(alias="from")] = DATASET_START
    end: Annotated[date, Field(alias="to")] = DATASET_END
    benchmark_symbol: Literal["^NSEI"] = "^NSEI"
    risk_free_rate: Annotated[float, Field(ge=0, le=0.20, allow_inf_nan=False)] = 0.06
    include: Annotated[list[RiskInclude], Field(min_length=1)] = list(get_args(RiskInclude))
    event_window: EventWindow = EventWindow()


@router.post("/risk/analyze", status_code=202, response_model=ApiEnvelope[AnalysisAccepted],
             responses=errors(400, 401, 404, 422, 429, 500, 503))
def analyze_risk(
    body: RiskRequest, request: Request, background: BackgroundTasks,
    session_id: NewOrExistingSession, connection: DatabaseConnection,
) -> dict:
    require_instrument(connection, body.instrument_symbol)
    check_range(body.start, body.end)
    bars = connection.execute(text("""
        SELECT count(*) FROM market_prices
        WHERE symbol = :symbol AND adjustment_status = 'raw' AND trade_date BETWEEN :start AND :end
    """), {"symbol": body.instrument_symbol, "start": body.start, "end": body.end}).scalar_one()
    if bars - 1 < 60:
        raise invalid("from", "the period must contain at least 60 daily returns", status=422)

    job_input = {**body.model_dump(mode="json", by_alias=True), "include": sorted(set(body.include))}
    data = queue_analysis(connection, request, background, session_id, "E3", "risk_return",
                          "analyze_risk", job_input, "risk")
    return envelope(request, data, NOT_ADVICE, HISTORICAL)


@router.get("/risk/{analysis_id}", response_model=ApiEnvelope[RiskAnalysis], responses=POLL_ERRORS)
def get_risk(analysis_id: UUID, request: Request, session_id: ExistingSession, connection: DatabaseConnection) -> dict:
    return envelope(request, analysis_data(connection, analysis_id, session_id, "E3"), NOT_ADVICE, HISTORICAL)


# --- Engine 4: reports ------------------------------------------------------------


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[CleanText, Field(min_length=3, max_length=120)] = "Investor report"
    analysis_refs: Annotated[list[ReportAnalysisRef], Field(min_length=1, max_length=5)]
    sections: Annotated[list[ReportSection], Field(min_length=1)] = list(get_args(ReportSection))
    format: Literal["html"] = "html"


@router.post("/reports/generate", status_code=202, response_model=ApiEnvelope[ReportAccepted],
             responses=errors(400, 401, 403, 404, 422, 429, 500, 502, 503, 504))
def generate_report(
    body: ReportRequest, request: Request, background: BackgroundTasks,
    session_id: ExistingSession, connection: DatabaseConnection,
) -> dict:
    ids = [ref.analysis_id for ref in body.analysis_refs]
    if len(set(ids)) != len(ids):
        raise invalid("analysis_refs", "must not repeat an analysis")
    stored = {
        row.id: row for row in connection.execute(
            select(analysis_results.c.id, analysis_results.c.session_id, analysis_results.c.engine,
                   analysis_results.c.status).where(analysis_results.c.id.in_(ids))
        )
    }
    for index, ref in enumerate(body.analysis_refs):
        row = stored.get(ref.analysis_id)
        if row is None:
            raise ApiError(404, "NOT_FOUND", f"Analysis {ref.analysis_id} was not found.")
        require_owner(session_id, row.session_id)
        if row.engine != ref.engine:
            raise invalid(f"analysis_refs.{index}.engine", f"does not match analysis {ref.analysis_id}", status=422)
        if row.status != JobStatus.SUCCEEDED:
            raise invalid(f"analysis_refs.{index}", f"analysis {ref.analysis_id} has not succeeded", status=422)

    refs = [ref.model_dump(mode="json") for ref in body.analysis_refs]
    report_id = create_job(
        connection, reports, session_id=session_id, title=body.title, analysis_refs=refs,
        disclaimers=[NOT_ADVICE, HISTORICAL], methodology_version=METHODOLOGY_VERSION,
    )
    database_engine = request.app.state.database_engine
    job_input = {"report_id": str(report_id), "analysis_refs": refs, "sections": list(dict.fromkeys(body.sections))}

    async def work() -> dict:
        if engines.compose_report is None:
            raise JobFailure("DATA_UNAVAILABLE", engines.unavailable_message("compose_report"))
        # ReportOutput rejects any numeric-guard violation, so such a report fails instead.
        return ReportOutput.model_validate(await engines.compose_report(database_engine, job_input)).model_dump(mode="json")

    background.add_task(run_job, database_engine, reports, report_id, work)
    return envelope(request, {"report_id": report_id, "status": JobStatus.QUEUED,
                              "poll_url": f"/api/v1/reports/{report_id}"}, NOT_ADVICE)


def report_data(row: Row) -> dict:
    data = {
        "report_id": row.id, "status": row.status, "title": row.title, "generated_at": row.completed_at,
        "methodology_version": row.methodology_version, "disclaimers": row.disclaimers,
    }
    if row.status == JobStatus.SUCCEEDED:
        data.update(sections=row.sections, sources=row.sources, limitations=row.limitations,
                    numeric_guard=row.numeric_guard, render_url=f"/api/v1/reports/{row.id}?format=html")
    return data


@router.get("/reports/{report_id}", response_model=ApiEnvelope[ReportAnalysis],
            responses={**POLL_ERRORS, 200: {"content": {"text/html": {"schema": {"type": "string"}}}}})
def get_report(
    report_id: UUID, request: Request, response: Response, connection: DatabaseConnection,
    format: Literal["json", "html"] = "json",
) -> dict | HTMLResponse:
    # Share-by-link: anyone holding the unlisted UUID may read the report.
    row = read_job(connection, reports, report_id, None)
    response.headers["Cache-Control"] = "private, no-store"
    if format == "html" and row.status == JobStatus.SUCCEEDED:
        if engines.render_report_html is None:
            raise unavailable("render_report_html")
        return HTMLResponse(engines.render_report_html(row._asdict()), headers={
            "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
            "X-Robots-Tag": "noindex, nofollow", "X-Content-Type-Options": "nosniff",
        })
    return envelope(request, report_data(row), *row.disclaimers)
