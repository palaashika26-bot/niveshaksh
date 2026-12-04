"""Persisted analysis and report jobs: queued -> running -> succeeded | failed.

Routes insert a job with `create_job`, commit, return HTTP 202 and schedule `run_job`
as a BackgroundTask. Polling reads use `read_job`. The database row is the only state,
so a restart loses nothing but the in-flight work, and `read_job` turns a job abandoned
by a crash or deploy into a visible `ANALYSIS_TIMEOUT` failure.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta
from time import perf_counter
from typing import Any
from uuid import UUID

from sqlalchemy import Column, DateTime, Integer, Interval, MetaData, Row, Table, Text, cast, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID as PG_UUID
from sqlalchemy.engine import Connection, Engine

from .api_models import JobStatus, NumericGuardResult
from .errors import ApiError
from .sessions import require_owner


JOB_TIMEOUT_SECONDS = 120
STALE_AFTER = timedelta(minutes=10)
ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
FAILURE_STATUS = {
    "VALIDATION_ERROR": 422,
    "NO_FINANCIAL_CLAIM_FOUND": 422,
    "UNSUPPORTED_METRIC": 422,
    "INTERNAL_ERROR": 500,
    "UPSTREAM_AI_FAILURE": 502,
    "DATA_UNAVAILABLE": 503,
    "ANALYSIS_TIMEOUT": 504,
}
TIMEOUT_MESSAGE = "The analysis took too long. Please retry."
INTERNAL_MESSAGE = "The analysis failed unexpectedly. Please retry."

logger = logging.getLogger("niveshaksh.jobs")
_status = ENUM(*(status.value for status in JobStatus), name="job_status", create_type=False)
_timestamp = DateTime(timezone=True)
_metadata = MetaData()


def _job_table(name: str, *columns: Column) -> Table:
    return Table(
        name, _metadata,
        Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()),
        Column("session_id", PG_UUID(as_uuid=True), nullable=False),
        Column("status", _status, nullable=False, server_default=JobStatus.QUEUED.value),
        Column("methodology_version", Text, nullable=False),
        Column("error_code", Text),
        Column("user_message", Text),
        Column("started_at", _timestamp),
        Column("completed_at", _timestamp),
        Column("created_at", _timestamp, server_default=func.now()),
        *columns,
    )


analysis_results = _job_table(
    "analysis_results",
    Column("engine", ENUM("E1", "E2", "E3", "E4", name="engine_code", create_type=False), nullable=False),
    Column("analysis_type", Text, nullable=False),
    Column("input_hash", Text, nullable=False),
    Column("input_refs", JSONB, nullable=False),
    Column("output", JSONB),
    Column("assumptions", JSONB),
    Column("limitations", JSONB),
    Column("internal_detail", Text),
    Column("duration_ms", Integer),
)
reports = _job_table(
    "reports",
    Column("title", Text, nullable=False),
    Column("analysis_refs", JSONB, nullable=False),
    Column("sections", JSONB),
    Column("sources", JSONB),
    Column("limitations", JSONB),
    Column("disclaimers", JSONB, nullable=False),
    Column("numeric_guard", JSONB),
    Column("expires_at", _timestamp, nullable=False, server_default=text("now() + interval '90 days'")),
)


class JobFailure(Exception):
    """Raised by job work to end the job as `failed` with a contract error code."""

    def __init__(self, code: str, user_message: str):
        if code not in FAILURE_STATUS:
            raise ValueError(f"Unknown job error code: {code}")
        super().__init__(code)
        self.code = code
        self.user_message = user_message


def create_job(connection: Connection, table: Table, **values: Any) -> UUID:
    """Insert a queued job inside the request transaction and return its id."""
    return connection.execute(insert(table).values(**values).returning(table.c.id)).scalar_one()


def find_reusable_analysis(
    connection: Connection, session_id: UUID, engine: str, analysis_type: str,
    input_hash: str, methodology_version: str,
) -> Row | None:
    """Serialize matching submissions within one owner and methodology version."""
    key = "|".join((str(session_id), engine, analysis_type, methodology_version, input_hash))
    connection.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))
    job = analysis_results.c
    return connection.execute(
        select(job.id, job.status, job.input_refs)
        .where(
            job.session_id == session_id, job.engine == engine, job.analysis_type == analysis_type,
            job.input_hash == input_hash, job.methodology_version == methodology_version,
            (job.status == JobStatus.SUCCEEDED) | (
                job.status.in_(ACTIVE)
                & (func.coalesce(job.started_at, job.created_at) > func.now() - cast(STALE_AFTER, Interval))
            ),
        )
        .order_by(job.created_at.desc(), job.id.desc())
        .limit(1)
    ).one_or_none()


def _claim(engine: Engine, table: Table, job_id: UUID) -> bool:
    with engine.begin() as connection:
        return connection.execute(
            update(table)
            .where(
                table.c.id == job_id,
                table.c.status == JobStatus.QUEUED,
                table.c.created_at > func.now() - cast(STALE_AFTER, Interval),
            )
            .values(status=JobStatus.RUNNING, started_at=func.now())
        ).rowcount == 1


def _finish(engine: Engine, table: Table, job_id: UUID, values: dict[str, Any]) -> None:
    # Only a running job may finish: a late result never overwrites a recovered failure.
    with engine.begin() as connection:
        columns = {key: value for key, value in values.items() if key != "claim_artifacts"}
        finished = connection.execute(
            update(table)
            .where(table.c.id == job_id, table.c.status == JobStatus.RUNNING)
            .values(completed_at=func.now(), **columns)
        )
        if table is analysis_results and finished.rowcount == 1 and "claim_artifacts" in values:
            persist_claim_artifacts(connection, job_id, values["claim_artifacts"])
        output = values.get("output", {})
        if (table is analysis_results and finished.rowcount == 1
                and values["status"] == JobStatus.SUCCEEDED and "outcome" in output):
            connection.execute(text("""
                INSERT INTO financial_claims (
                    analysis_id, source_text, claim_text, claim_category, claimed_metric, claimed_value,
                    claimed_unit, claimed_period_label, period_start, period_end, symbol, extraction_method,
                    verification_status, verification_detail
                )
                SELECT id, input_refs ->> 'claim_text', input_refs ->> 'claim_text', 'financial_figure',
                       input_refs ->> 'metric', CAST(input_refs ->> 'claimed_value' AS numeric),
                       CAST(input_refs ->> 'claimed_unit' AS unit_code), input_refs #>> '{period,label}',
                       CAST(input_refs #>> '{period,start}' AS date), CAST(input_refs #>> '{period,end}' AS date),
                       input_refs ->> 'instrument_symbol', 'structured', :verdict, CAST(:detail AS jsonb)
                FROM analysis_results
                WHERE id = :id AND engine = 'E1' AND analysis_type = 'claim_verification'
            """), {"id": job_id, "verdict": output["outcome"]["verdict"], "detail": json.dumps(output)})


def persist_claim_artifacts(connection, job_id, artifacts):
    upload_id = connection.execute(text("""
        UPDATE uploaded_content AS upload
        SET extracted_text = :transcript, text_source = CAST(:source AS text_source)
        FROM analysis_results AS job
        WHERE job.id = :id AND job.engine = 'E2' AND job.analysis_type = 'claim_analysis'
          AND upload.id = CAST(job.input_refs ->> 'upload_id' AS uuid)
          AND upload.session_id = job.session_id AND upload.expires_at > now()
        RETURNING upload.id
    """), {"id": job_id, "transcript": artifacts["transcript"], "source": artifacts["text_source"]}).scalar_one()
    rows = [{**row, "analysis_id": job_id, "upload_id": upload_id, "transcript": artifacts["transcript"],
             "verification_detail": json.dumps(row["verification_detail"])} for row in artifacts["claims"]]
    if rows:
        connection.execute(text("""
            INSERT INTO financial_claims (analysis_id, upload_id, source_text, claim_text, span_start, span_end,
                                          claim_category, claimed_metric, claimed_value, claimed_unit, claimed_period_label,
                                          period_start, period_end, symbol, extraction_method, verification_status, verification_detail)
            VALUES (:analysis_id, :upload_id, :transcript, :claim_text, :span_start, :span_end,
                    CAST(:claim_category AS claim_category), :metric, :claimed_value, CAST(:claimed_unit AS unit_code), :period_label,
                    CAST(:period_start AS date), CAST(:period_end AS date), :symbol, 'llm_span', :verification_status,
                    CAST(:verification_detail AS jsonb))
        """), rows)


def _validate_result(table: Table, result: dict[str, Any]) -> None:
    if table is analysis_results:
        if not isinstance(result.get("output"), dict) or result.keys() - {"output", "assumptions", "limitations", "claim_artifacts"}:
            raise ValueError("Invalid analysis job result columns.")
    elif table is reports:
        if not isinstance(result.get("sections"), list) or result.keys() - {"sections", "sources", "limitations", "numeric_guard"}:
            raise ValueError("Invalid report job result columns.")
        NumericGuardResult.model_validate(result.get("numeric_guard"))
    else:
        raise ValueError("Unknown job table.")


async def run_job(
    engine: Engine,
    table: Table,
    job_id: UUID,
    work: Callable[[], Awaitable[dict[str, Any]]],
    *,
    timeout_seconds: float = JOB_TIMEOUT_SECONDS,
) -> None:
    """Run one queued job to a terminal state. Never raises.

    `work` returns the result columns for the table (`output` for analyses; `sections`,
    `sources`, `limitations`, `numeric_guard` for reports). Wrap CPU-bound engine code
    in `asyncio.to_thread`. A timed-out thread may keep running, but its result is
    discarded because the job is no longer `running`.
    """
    try:
        if not await asyncio.to_thread(_claim, engine, table, job_id):
            return
    except Exception as exception:
        logger.error("job_claim_failed", extra={"job_id": str(job_id), "exception_type": type(exception).__name__})
        return

    started_at = perf_counter()
    internal_detail = None
    try:
        async with asyncio.timeout(timeout_seconds):
            result = await work()
            _validate_result(table, result)
        # A worker can catch cancellation or spend time in synchronous code.
        if perf_counter() - started_at >= timeout_seconds:
            raise TimeoutError
        values = {**result, "status": JobStatus.SUCCEEDED}
    except JobFailure as failure:
        values = {"status": JobStatus.FAILED, "error_code": failure.code, "user_message": failure.user_message}
    except TimeoutError:
        values = {"status": JobStatus.FAILED, "error_code": "ANALYSIS_TIMEOUT", "user_message": TIMEOUT_MESSAGE}
    except Exception as exception:
        # Store the exception type only: messages can carry inputs or provider details.
        internal_detail = type(exception).__name__
        values = {"status": JobStatus.FAILED, "error_code": "INTERNAL_ERROR", "user_message": INTERNAL_MESSAGE}

    for _ in range(2):
        if "duration_ms" in table.c:
            values["duration_ms"] = round((perf_counter() - started_at) * 1000)
        if internal_detail and "internal_detail" in table.c:
            values["internal_detail"] = internal_detail
        try:
            await asyncio.to_thread(_finish, engine, table, job_id, values)
            return
        except Exception as exception:
            internal_detail = type(exception).__name__
            logger.error("job_finish_failed", extra={"job_id": str(job_id), "exception_type": internal_detail})
        if values["status"] != JobStatus.SUCCEEDED:
            break
        # The result was rejected (for example by the report numeric-guard CHECK): fail instead.
        values = {"status": JobStatus.FAILED, "error_code": "INTERNAL_ERROR", "user_message": INTERNAL_MESSAGE}
    # If no write succeeded the row stays `running`, and read_job fails it after STALE_AFTER.


def read_job(
    connection: Connection, table: Table, job_id: UUID, session_id: UUID | None, *,
    expected_engine: str | None = None,
) -> Row:
    """Load a job for polling. Pass `session_id=None` only for share-by-link reports.

    Returns the row for `queued`, `running` and `succeeded`. A failed job raises its
    contract error. An active job older than STALE_AFTER is failed here first.
    """
    if session_id is None and table is not reports:
        raise ApiError(401, "SESSION_REQUIRED", "An active anonymous session is required.")

    past_deadline = (func.coalesce(table.c.started_at, table.c.created_at)
                     <= func.now() - cast(STALE_AFTER, Interval))
    query = select(table, past_deadline.label("_past_deadline")).where(table.c.id == job_id)
    if table is reports:
        query = query.where(table.c.expires_at > func.now())
    if expected_engine is not None:
        query = query.where(table.c.engine == expected_engine)
    row = connection.execute(query).one_or_none()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "The requested job was not found.")
    if session_id is not None:
        require_owner(session_id, row.session_id)

    if row.status in ACTIVE and row._past_deadline:
        # Commit the recovery separately: the request transaction rolls back when the
        # failure below is raised as an HTTP error.
        with connection.engine.begin() as recovery:
            recovered = recovery.execute(
                update(table)
                .where(
                    table.c.id == job_id,
                    table.c.status.in_(ACTIVE),
                    past_deadline,
                )
                .values(
                    status=JobStatus.FAILED, error_code="ANALYSIS_TIMEOUT",
                    user_message=TIMEOUT_MESSAGE, completed_at=func.now(),
                )
                .returning(*table.c)
            ).one_or_none()
        row = recovered or connection.execute(query).one_or_none()
        if row is None:
            raise ApiError(404, "NOT_FOUND", "The requested job was not found.")

    if row.status == JobStatus.FAILED:
        code = row.error_code if row.error_code in FAILURE_STATUS else "INTERNAL_ERROR"
        raise ApiError(FAILURE_STATUS[code], code, row.user_message or INTERNAL_MESSAGE)
    return row
