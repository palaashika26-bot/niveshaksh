"""Phase 4 routes against the local archive and a disposable PostgreSQL database."""

import os
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text

from app.config import Settings
from app.main import create_app
from app.rate_limits import RequestLimits
from app.research_seed import research_files, seed_research


URL = os.environ.get("TEST_DATABASE_URL")
DATASET = Path(os.environ.get("NIVESHAKSH_DATASET", Path(__file__).resolve().parents[3] / "Niveshaksh_dataset_2026-11-27.zip"))
pytestmark = pytest.mark.skipif(not URL or not DATASET.exists(), reason="Requires a disposable TEST_DATABASE_URL and the research archive")
QUARTER = {"label": "Q2 FY27", "start": "2026-07-01", "end": "2026-09-30"}


def seed_twice(engine, path):
    for _ in range(2):
        with engine.begin() as db:
            expected = seed_research(db, path)
            for table in ("market_prices", "fund_nav", "company_documents", "corporate_actions", "anomalies"):
                assert db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == expected[table]
            assert db.execute(text("SELECT count(*) FROM analysis_results WHERE session_id = CAST('00000000-0000-0000-0000-000000000000' AS uuid)")).scalar_one() == 6


@pytest.fixture(scope="module")
def seeded_api():
    engine = create_engine(URL)
    try:
        seed_twice(engine, DATASET)
        app = create_app(Settings(database_url=URL, app_env="development", _env_file=None))
        with TestClient(app) as client:
            yield client
    finally:
        engine.dispose()


def get_data(response, expected=200):
    assert response.status_code == expected, response.text
    return response.json()["data"]


def verify(client, symbol, metric, claim, value, unit="INR_crore", basis="consolidated"):
    accepted = get_data(client.post("/api/v1/verification/analyze", json={
        "instrument_symbol": symbol, "metric": metric, "claim_text": claim, "claimed_value": value,
        "claimed_unit": unit, "basis": basis, "period": QUARTER,
    }), 202)
    return get_data(client.get(accepted["poll_url"]))


def test_filed_examples_and_missing_evidence(seeded_api):
    tcs = verify(seeded_api, "TCS.NS", "revenue", "Consolidated revenue from operations", 731_885, "INR_million")
    assert tcs["outcome"]["verdict"] == "SUPPORTED" and tcs["outcome"]["difference"] == 0.5
    assert tcs["evidence"][0]["page"] == 8 and len(tcs["evidence"][0]["sha256"]) == 64
    infy = verify(seeded_api, "INFY.NS", "revenue", "Consolidated revenue from operations", 49_109.1794)
    assert infy["outcome"]["verdict"] == "CONTRADICTED" and infy["outcome"]["filed_value"] == 49_244
    assert infy["outcome"]["difference"] == pytest.approx(-134.8206)
    assert infy["evidence"][0]["page"] is None and "Sep-30-2026 column" in infy["evidence"][0]["location"]
    missing = verify(seeded_api, "RELIANCE.NS", "eps_basic", "Filed basic EPS for the quarter", 18.88, "INR_per_share")
    assert missing["outcome"]["verdict"] == "INCONCLUSIVE" and missing["outcome"]["filed_value"] is None
    assert missing["vendor_context"]["value"] == 18.88 and not missing["evidence"]


def test_accounting_definitions_and_basis(seeded_api):
    icici = verify(seeded_api, "ICICIBANK.NS", "revenue", "Vendor revenue matches the filing", 88_238.17)
    assert icici["outcome"]["verification_path"] == "definition_unresolved"
    assert icici["outcome"]["filed_value"] is None and "nearest filed line" in icici["evidence"][0]["line_item"]
    derived = verify(seeded_api, "RELIANCE.NS", "revenue", "Revenue from operations after excise duty", 330_601)
    assert derived["outcome"]["verdict"] == "SUPPORTED" and derived["outcome"]["evidence_quality"] == "filed_derived"
    assert derived["related_filings"][0]["value"] == 332_861
    alternate = verify(seeded_api, "TCS.NS", "net_income", "Standalone profit reported this quarter", 13_884, basis="standalone")
    assert alternate["outcome"]["verification_path"] == "basis_mismatch"
    hdfc = verify(seeded_api, "HDFCBANK.NS", "eps_basic", "Consolidated basic earnings per share", 13.43, "INR_per_share")
    assert hdfc["outcome"]["verdict"] == "SUPPORTED" and hdfc["limitations"][0]["id"] == "L9"


def test_seeded_market_funds_anomalies_and_provenance(seeded_api):
    status = get_data(seeded_api.get("/api/v1/system/status"))
    assert status["dataset"]["reconciliation_rows"] == 39
    assert {item["id"]: item["state"] for item in status["engines"]} == {
        "E1": "ready", "E2": "degraded", "E3": "ready", "E4": "ready",
    }
    market_keys = {
        "ann_volatility": "ann_vol", "sharpe": "sharpe_rf6pct", "sharpe_rf0": "sharpe_rf0", "beta": "beta_vs_nifty",
        "price_return": "price_return", "total_return": "total_return", "max_drawdown": "max_drawdown",
        "var_95_1d_historical": "var95_1d_historical", "var_95_1d_parametric": "var95_1d_parametric",
    }
    with research_files(DATASET) as files:
        for row in files.csv("results/risk_metrics.csv"):
            metrics = get_data(seeded_api.get(f"/api/v1/market/{row['ticker']}/metrics"))
            assert metrics["period"]["n_returns"] == int(row["n_returns"])
            for key, reference in market_keys.items():
                assert metrics["metrics"][key]["value"] == pytest.approx(float(row[reference]), rel=0, abs=1e-12)
            assert metrics["metrics"]["max_drawdown"]["peak_date"] == row["mdd_peak_date"]
        for row in files.csv("results/fund_checks.csv"):
            metrics = get_data(seeded_api.get(f"/api/v1/funds/{row['scheme_code']}/metrics"))
            assert metrics["period"]["common_days"] == int(row["n_common_days"])
            assert metrics["metrics"]["tracking_error_ann"]["value"] == pytest.approx(float(row["tracking_error_ann_vs_PR"]), rel=0, abs=1e-12)
    tcs = get_data(seeded_api.get("/api/v1/market/TCS.NS/history?limit=1"))
    assert tcs["count"] == 248 and tcs["series"][0]["ret_tr_simple"] is None
    assert tcs["series"][0]["tr_index"] == 100
    reliance = get_data(seeded_api.get("/api/v1/instruments/RELIANCE.NS"))
    assert any("non-trading day and dropped" in issue for issue in reliance["data_quality_issues"])
    flags = get_data(seeded_api.get("/api/v1/anomalies?limit=100"))
    assert flags["count"] == 69 and flags["classification_totals"] == {
        "explained_by_disclosure": 11, "explained_by_corporate_action": 3, "unexplained": 46, "n_a": 9,
    }
    suspect = next(item for item in flags["items"] if item["data_quality_note"])
    assert suspect["value"] == 4_286_728_810 and suspect["provenance"]["source_row"] == 244
    nav = get_data(seeded_api.get("/api/v1/funds/120716/nav?limit=1"))
    assert "AMFI NAV 182.365 and MFAPI NAV 182.365" in nav["provenance"]["reconciliation"]


def test_risk_poll_custom_window_and_insufficient_returns(seeded_api):
    request = {"instrument_symbol": "ICICIBANK.NS", "event_window": {"pre": 3, "post": 7},
               "risk_free_rate": 0.03, "include": ["sharpe", "anomalies", "event_study"]}
    accepted = get_data(seeded_api.post("/api/v1/risk/analyze", json=request), 202)
    result = get_data(seeded_api.get(accepted["poll_url"]))
    assert result["status"] == "succeeded" and result["event_study"]["events"] == 2
    assert set(result["metrics"]) == {"sharpe", "sharpe_rf0"}
    assert "3.00%" in result["assumptions"][0]["text"]
    assert result["event_study"]["windows"] == ["(+0,+1)", "(-3,+7)"]
    assert any(item["day0_trading_date"] == "2026-07-20" for item in result["event_study"]["items"])
    repeated = get_data(seeded_api.post("/api/v1/risk/analyze", json=request), 202)
    assert repeated["analysis_id"] == accepted["analysis_id"]
    insufficient = seeded_api.get("/api/v1/market/TCS.NS/metrics", params={"from": date(2026, 11, 20).isoformat()})
    assert insufficient.status_code == 422 and insufficient.json()["error"]["code"] == "VALIDATION_ERROR"


def test_tcs_report_from_seeded_engine_results(seeded_api):
    seeded_api.app.state.request_limits = RequestLimits()
    claim = verify(seeded_api, "TCS.NS", "revenue", "Consolidated revenue from operations", 73_188)
    risk = get_data(seeded_api.post("/api/v1/risk/analyze", json={"instrument_symbol": "TCS.NS", "include": ["returns", "drawdown"]}), 202)
    assert get_data(seeded_api.get(risk["poll_url"]))["status"] == "succeeded"
    accepted = get_data(seeded_api.post("/api/v1/reports/generate", json={
        "title": "TCS filing and study window", "analysis_refs": [
            {"engine": "E1", "analysis_id": claim["analysis_id"]}, {"engine": "E3", "analysis_id": risk["analysis_id"]},
        ],
    }), 202)
    with TestClient(seeded_api.app) as anonymous:
        report = get_data(anonymous.get(accepted["poll_url"]))
        html = anonymous.get(accepted["poll_url"], params={"format": "html"})
    assert html.status_code == 200 and report["status"] == "succeeded"
    assert "73,188 INR crore" in html.text and "page 8" in html.text
    assert "-12.98%" in html.text and "dividend-adjusted" in html.text
    assert "NIFTY 50 price index" in html.text and "omits dividend reinvestment" in html.text
    assert report["numeric_guard"] == {"checked": True, "violations": 0}


def test_user_claim_routes_to_seeded_filing_and_persists_its_span(seeded_api, monkeypatch):
    from app import claim_analysis
    from app.claim_extraction import Candidate

    original = seeded_api.app.state.settings
    configured = original.model_copy(update={"llm_api_key": SecretStr("test-provider-key"), "llm_model": "test-model"})
    monkeypatch.setattr(seeded_api.app.state, "settings", configured)
    seeded_api.app.state.request_limits = RequestLimits()
    quote = "TCS reported consolidated revenue of INR 73,188 crore in Q2 FY27."
    source = f"{quote}\nGuaranteed 40% returns in 3 months. Act now!"

    def extract(data, settings):
        assert data == source and settings is configured
        return [Candidate(quote=quote, start=0, end=len(quote), category="financial_figure")]

    monkeypatch.setattr(claim_analysis, "extract_candidates", extract)
    accepted = get_data(seeded_api.post("/api/v1/claims/analyze", json={"text": source}), 202)
    result = get_data(seeded_api.get(accepted["poll_url"]))
    assert result["claims"][0]["verification"]["status"] == "SUPPORTED"
    assert result["numbers_checked"][0]["evidence"][0]["page"] == 8
    assert {item["code"] for item in result["risk_indicators"]} >= {"GUARANTEED_RETURN", "URGENCY_PRESSURE"}
    with seeded_api.app.state.database_engine.connect() as connection:
        row = connection.execute(text("""
            SELECT claim_text, span_start, span_end, verification_status FROM financial_claims
            WHERE analysis_id = CAST(:id AS uuid) AND upload_id = CAST(:upload_id AS uuid)
        """), {"id": accepted["analysis_id"], "upload_id": accepted["upload_id"]}).one()
    assert tuple(row) == (quote, 0, len(quote), "SUPPORTED")
