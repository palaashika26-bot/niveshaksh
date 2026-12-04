from asyncio import run
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.sql import Insert, Update

from app import claim_analysis as e2, risk
from app.claim_extraction import Candidate, TextPage
from app.config import Settings
from app.jobs import JobFailure
from app.main import create_app


TCS = e2.Instrument("TCS.NS", "Tata Consultancy Services", "stock")
E1_QUOTE = "TCS reported consolidated revenue of INR 73,188 crore in Q2 FY27."
OPTIONS = {"verify_numbers": True}


def claim(quote, category="financial_figure", start=0):
    return Candidate(quote=quote, category=category, start=start, end=start + len(quote))


def test_mixed_excerpt_routes_a_separate_filing_claim_to_e1_and_keeps_indicators(monkeypatch):
    promo = "Guaranteed 40% returns in 3 months. Act now!"
    source = f"{E1_QUOTE}\n{promo}"

    def verify(connection, inputs):
        assert inputs["instrument_symbol"] == "TCS.NS"
        assert inputs["basis"] == "consolidated" and inputs["period"]["label"] == "Q2 FY27"
        assert inputs["claimed_value"] == 73188 and inputs["claimed_unit"] == "INR_crore"
        return {"outcome": {"verdict": "SUPPORTED", "filed_value": 73188}, "explanation": "Matches filing.",
                "evidence": [{"page": 8}]}

    monkeypatch.setattr(e2, "verify", verify)
    candidates = [claim(E1_QUOTE), claim(promo, "return_promise", len(E1_QUOTE) + 1)]
    result, artifacts = e2.assemble(object(), "text", source, [], candidates, [TCS], OPTIONS)
    assert [item["verification"]["status"] for item in result["claims"]] == ["SUPPORTED", "NOT_VERIFIABLE"]
    assert result["numbers_checked"][0]["evidence"] == [{"page": 8}]
    assert result["claims"][1]["claimed_value"] == 0.4 and result["claims"][1]["claimed_period_months"] == 3
    assert {item["code"] for item in result["risk_indicators"]} >= {"GUARANTEED_RETURN", "FIXED_RETURN_PROMISE", "URGENCY_PRESSURE"}
    for item in [*result["risk_indicators"], *result["extraction"]["claimed_entities"]]:
        start, end = item["span"]
        assert source[start:end] == (item.get("trigger_text") or item["text"])
    assert artifacts["transcript"] == source and artifacts["claims"][1]["span_start"] == len(E1_QUOTE) + 1


def test_registration_and_neutral_disclosure_keep_distinct_outcomes():
    text = "SEBI registered advisory. The supplied information is public."
    result, _ = e2.assemble(object(), "text", text, [], [claim(text, "registration_claim")], [], OPTIONS)
    assert result["claims"][0]["verification"]["status"] == "UNVERIFIABLE"
    assert result["risk_indicators"][0]["rule_id"] == "E2-R07"
    neutral = "Returns are not guaranteed and can decline. We do not promise 20% in 3 months. The fund disclosed a risk-free rate assumption."
    assert e2.language_indicators(neutral) == []
    with pytest.raises(JobFailure, match="NO_FINANCIAL_CLAIM_FOUND"):
        e2.assemble(object(), "text", "The document contains no relevant claim.", [], [], [], OPTIONS)


def test_numerical_optout_and_uncertain_ocr_digit_skip_downstream_engines(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("An unverified source must not reach E1")

    monkeypatch.setattr(e2, "verify", unexpected)
    transcript, locations = e2.transcript_from_pages([TextPage(1, "Heading", "pymupdf"), TextPage(2, E1_QUOTE, "ocr", True)])
    assert transcript == f"Heading\n\n{E1_QUOTE}"
    candidate = claim(E1_QUOTE, start=9)
    scanned, artifacts = e2.assemble(object(), "pdf", transcript, locations, [candidate], [TCS], OPTIONS)
    assert scanned["claims"][0]["verification"]["status"] == "UNVERIFIABLE" and scanned["numbers_checked"] == []
    assert artifacts["claims"][0]["verification_detail"]["page"] == 2
    skipped, _ = e2.assemble(object(), "text", E1_QUOTE, [], [claim(E1_QUOTE)], [TCS], {"verify_numbers": False})
    assert skipped["claims"][0]["verification"]["status"] == "NOT_CHECKED"


def test_ambiguous_and_foreign_currency_claims_do_not_get_a_filing_verdict(monkeypatch):
    monkeypatch.setattr(e2, "verify", lambda *args, **kwargs: pytest.fail("The amount or basis was ambiguous"))
    for quote in (E1_QUOTE.replace("INR", "USD"), E1_QUOTE.replace("73,188", "7,31,88"),
                  E1_QUOTE.replace("consolidated ", ""), E1_QUOTE.replace("73,188", "73,188 and INR 73,000"),
                  E1_QUOTE.replace("reported", "did not report")):
        fields, verified, detail = e2.check_claim(object(), claim(quote), TCS, True, True)
        assert verified["status"] == "NOT_VERIFIABLE" and detail is None


def test_return_context_uses_e3_windows_and_reports_small_sample(monkeypatch):
    series = pd.DataFrame({"date": pd.date_range("2025-11-26", periods=20), "tr_index": list(range(100, 120))})
    monkeypatch.setattr(risk, "load_market", lambda *args: (series, []))
    quote = "We promise 40% returns on TCS in 3 days."
    record, verified, checked = e2.check_claim(object(), claim(quote, "return_promise"), TCS, True, True)
    assert record["claimed_value"] == 0.4 and checked["engine"] == "E3"
    assert verified["status"] == "HISTORICAL_CONTEXT" and checked["windows"] == 17
    assert checked["fraction_meeting_claim"] == 0 and checked["best_return"] == pytest.approx(0.03)
    quote = quote.replace("3 days", "3 months")
    _, verified, checked = e2.check_claim(object(), claim(quote, "return_promise"), TCS, True, True)
    assert verified["status"] == "INSUFFICIENT_HISTORY" and checked["windows"] == 0
    assert checked["fraction_meeting_claim"] is None


def test_unconfigured_e2_fails_without_querying_the_upload_or_calling_a_provider():
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE"):
        run(e2.analyze_claim(None, {}, settings=Settings(llm_api_key=None, llm_model="", _env_file=None), session_id=uuid4()))


def test_e2_http_lifecycle_with_in_process_storage_and_provider_doubles(monkeypatch):
    upload_id, job_id = uuid4(), uuid4()
    upload, job, saved_claims = {}, {}, []

    def execute(statement, parameters=None):
        sql = " ".join(str(statement).split())
        if isinstance(statement, Insert):
            assert statement.table.name == "analysis_results"
            job.update(statement.compile().params, id=job_id, status="queued", _past_deadline=False)
            return SimpleNamespace(scalar_one=lambda: job_id)
        if isinstance(statement, Update):
            assert statement.table.name == "analysis_results"
            columns = statement.compile().params
            assert "claim_artifacts" not in columns
            job.update({key: value for key, value in columns.items() if key in {"status", "output", "error_code", "user_message"}})
            return SimpleNamespace(rowcount=1)
        if sql.startswith("INSERT INTO uploaded_content"):
            upload.update(parameters)
            return SimpleNamespace(scalar_one=lambda: upload_id)
        if sql.startswith("SELECT pg_advisory_xact_lock"):
            return None
        if sql.startswith("SELECT ") and "FROM analysis_results" in sql:
            return SimpleNamespace(one_or_none=lambda: SimpleNamespace(**job) if job else None)
        if sql.startswith("SELECT upload.kind"):
            assert parameters == {"id": upload_id, "session": upload["session_id"]}
            row = {"kind": upload["kind"], "sha256": upload["sha"], "extracted_text": upload["text"], "content": upload["content"]}
            return SimpleNamespace(mappings=lambda: SimpleNamespace(one_or_none=lambda: row))
        if sql.startswith("SELECT symbol, name, instrument_type"):
            return SimpleNamespace(all=lambda: [(TCS.symbol, TCS.name, TCS.kind)])
        if sql.startswith("UPDATE uploaded_content AS upload"):
            assert parameters["id"] == job_id and parameters["source"] == "user_text"
            assert parameters["transcript"] == E1_QUOTE
            return SimpleNamespace(scalar_one=lambda: upload_id)
        if sql.startswith("INSERT INTO financial_claims"):
            saved_claims.extend(parameters)
            return None
        pytest.fail(f"Unexpected query {sql}")

    connection = SimpleNamespace(execute=execute)
    engine = SimpleNamespace(begin=lambda: nullcontext(connection), connect=lambda: nullcontext(connection), dispose=lambda: None)
    monkeypatch.setattr(e2, "extract_candidates", lambda source, settings: [claim(source)])
    monkeypatch.setattr(e2, "verify", lambda *args: {
        "outcome": {"verdict": "SUPPORTED", "filed_value": 73188}, "explanation": "Matches the test filing fixture.",
        "evidence": [{"page": 8}],
    })
    app = create_app(Settings(database_url=None, llm_api_key="test-only", llm_model="test-model", _env_file=None))
    app.state.database_engine = engine
    with TestClient(app) as client, TestClient(app) as anonymous:
        accepted = client.post("/api/v1/claims/analyze", json={"text": E1_QUOTE})
        assert accepted.status_code == 202
        path = accepted.json()["data"]["poll_url"]
        assert anonymous.get(path).status_code == 401
        completed = client.get(path)
        assert completed.status_code == 200, completed.text
    data = completed.json()["data"]
    assert data["status"] == "succeeded" and data["claims"][0]["verification"]["status"] == "SUPPORTED"
    assert data["numbers_checked"][0]["source_span"] == [0, len(E1_QUOTE)]
    assert "claim_artifacts" not in data
    assert len(saved_claims) == 1 and saved_claims[0]["analysis_id"] == job_id and saved_claims[0]["upload_id"] == upload_id
