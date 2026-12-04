"""Job lifecycle against a migrated disposable PostgreSQL database.

Set TEST_DATABASE_URL to a database at `alembic upgrade head`; the tests skip otherwise.
"""

import asyncio
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, func, select, update

from app.errors import ApiError
from app.jobs import (
    JobFailure, _claim, _finish, analysis_results, create_job, read_job, reports, run_job,
)


URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def engine():
    engine = create_engine(URL)
    yield engine
    engine.dispose()


@pytest.fixture
def owner(engine):
    session_id = uuid4()
    yield session_id
    with engine.begin() as connection:
        for table in (analysis_results, reports):
            connection.execute(delete(table).where(table.c.session_id == session_id))


def new_analysis(engine, owner):
    with engine.begin() as connection:
        return create_job(
            connection, analysis_results, session_id=owner, engine="E3", analysis_type="risk",
            input_hash="sha256:" + "0" * 64, input_refs={"symbol": "TCS"}, methodology_version="niv-1.0.0",
        )


def poll(engine, job_id, session_id):
    # Same transaction shape as the get_database dependency: an ApiError rolls it back.
    with engine.begin() as connection:
        return read_job(connection, analysis_results, job_id, session_id)


def poll_error(engine, job_id, session_id):
    with pytest.raises(ApiError) as caught:
        poll(engine, job_id, session_id)
    return caught.value


def stored(engine, job_id):
    with engine.connect() as connection:
        return connection.execute(select(analysis_results).where(analysis_results.c.id == job_id)).one()


def test_success_is_persisted_and_stable_across_reads(engine, owner):
    job_id = new_analysis(engine, owner)
    assert poll(engine, job_id, owner).status == "queued"

    async def work():
        return {"output": {"total_return": -0.12}}

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    first, second = poll(engine, job_id, owner), poll(engine, job_id, owner)
    assert first.status == second.status == "succeeded"
    assert first.output == second.output == {"total_return": -0.12}
    assert first.started_at and first.completed_at and first.duration_ms is not None


def test_job_failure_keeps_contract_code(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        raise JobFailure("DATA_UNAVAILABLE", "The price series is missing.")

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    error = poll_error(engine, job_id, owner)
    assert (error.status_code, error.code, error.detail) == (503, "DATA_UNAVAILABLE", "The price series is missing.")


def test_unexpected_exception_hides_its_message(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        raise RuntimeError("secret provider detail")

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    error = poll_error(engine, job_id, owner)
    assert (error.status_code, error.code) == (500, "INTERNAL_ERROR")
    row = stored(engine, job_id)
    assert row.internal_detail == "RuntimeError"
    assert "secret" not in row.user_message


def test_timeout_fails_the_job(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        await asyncio.sleep(5)
        return {"output": {}}

    asyncio.run(run_job(engine, analysis_results, job_id, work, timeout_seconds=0.2))
    assert poll_error(engine, job_id, owner).code == "ANALYSIS_TIMEOUT"


def test_work_that_swallows_cancellation_cannot_succeed(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            return {"output": {"late": True}}

    asyncio.run(run_job(engine, analysis_results, job_id, work, timeout_seconds=0.05))
    assert poll_error(engine, job_id, owner).code == "ANALYSIS_TIMEOUT"
    assert stored(engine, job_id).output is None


def test_job_output_cannot_change_ownership(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        return {"output": {}, "session_id": uuid4()}

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    assert poll_error(engine, job_id, owner).code == "INTERNAL_ERROR"
    assert stored(engine, job_id).session_id == owner


def test_database_rejected_output_is_recorded_as_failure(engine, owner):
    job_id = new_analysis(engine, owner)

    async def work():
        return {"output": {"text": "contains a null character\x00"}}

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    assert poll_error(engine, job_id, owner).code == "INTERNAL_ERROR"
    assert stored(engine, job_id).output is None


@pytest.mark.parametrize("status, column", [("running", "started_at"), ("queued", "created_at")])
def test_job_abandoned_by_restart_fails_and_stays_failed(engine, owner, status, column):
    job_id = new_analysis(engine, owner)
    with engine.begin() as connection:
        connection.execute(
            update(analysis_results).where(analysis_results.c.id == job_id)
            .values(status=status, **{column: func.now() - func.make_interval(0, 0, 0, 0, 0, 11)})
        )

    assert not _claim(engine, analysis_results, job_id)

    error = poll_error(engine, job_id, owner)
    assert (error.status_code, error.code) == (504, "ANALYSIS_TIMEOUT")
    # The recovery survives the rollback of the polling transaction.
    assert stored(engine, job_id).status == "failed"

    # A worker that comes back late cannot overwrite the recovered failure.
    _finish(engine, analysis_results, job_id, {"status": "succeeded", "output": {"late": True}})
    assert stored(engine, job_id).status == "failed"
    assert poll_error(engine, job_id, owner).code == "ANALYSIS_TIMEOUT"


def test_recent_running_job_is_left_alone(engine, owner):
    job_id = new_analysis(engine, owner)
    assert _claim(engine, analysis_results, job_id)
    assert poll(engine, job_id, owner).status == "running"


def test_job_runs_at_most_once(engine, owner):
    job_id = new_analysis(engine, owner)
    calls = []

    async def work():
        calls.append(1)
        return {"output": {}}

    asyncio.run(run_job(engine, analysis_results, job_id, work))
    asyncio.run(run_job(engine, analysis_results, job_id, work))
    assert calls == [1]


def test_ownership_and_missing_jobs(engine, owner):
    job_id = new_analysis(engine, owner)
    assert poll_error(engine, job_id, None).code == "SESSION_REQUIRED"
    assert poll_error(engine, job_id, uuid4()).code == "NOT_OWNER"
    assert poll_error(engine, uuid4(), owner).code == "NOT_FOUND"


def test_report_job_success_and_share_by_link(engine, owner):
    with engine.begin() as connection:
        job_id = create_job(
            connection, reports, session_id=owner, title="TCS check", methodology_version="niv-1.0.0",
            analysis_refs=[{"engine": "E3", "analysis_id": str(uuid4())}], disclaimers=["Not advice."],
        )

    async def work():
        return {"sections": [{"id": "summary"}], "numeric_guard": {"checked": True, "violations": 0}}

    asyncio.run(run_job(engine, reports, job_id, work))
    with engine.begin() as connection:
        row = read_job(connection, reports, job_id, None)
    assert row.status == "succeeded" and row.sections == [{"id": "summary"}]


def test_report_numeric_guard_violation_fails_instead_of_succeeding(engine, owner):
    with engine.begin() as connection:
        job_id = create_job(
            connection, reports, session_id=owner, title="TCS check", methodology_version="niv-1.0.0",
            analysis_refs=[], disclaimers=["Not advice."],
        )

    async def work():
        return {"sections": [{"id": "summary"}], "numeric_guard": {"checked": True, "violations": 2}}

    # A rejected result must leave a terminal failure that can be read by polling.
    asyncio.run(run_job(engine, reports, job_id, work))
    with engine.begin() as connection:
        status = connection.execute(select(reports.c.status).where(reports.c.id == job_id)).scalar_one()
    assert status == "failed"
