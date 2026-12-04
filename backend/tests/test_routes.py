"""HTTP checks for the 18 MVP routes against a migrated disposable PostgreSQL database.

Set TEST_DATABASE_URL to a database at `alembic upgrade head`; the tests skip otherwise.
The fixture rows below are synthetic test values, not research data, and are removed
after the module runs. Engines are faked only to exercise the job plumbing.
"""

import io
import json
import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app import analysis_routes, engines, rate_limits, sessions
from app.config import Settings
from app.main import create_app


URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")
STOCK, INDEX, FUND = "ZZTEST.NS", "^ZZTEST", "ZZ0001"
START = date(2025, 11, 26)


@pytest.fixture(scope="module")
def app():
    engine = create_engine(URL)
    with engine.begin() as db:
        started = db.execute(text("SELECT now()")).scalar_one()
        source = db.execute(text("SELECT id FROM data_sources WHERE code = 'yahoo_ohlcv'")).scalar_one()
        db.execute(text("""
            INSERT INTO instruments (symbol, name, instrument_type, exchange, data_source_id) VALUES
              (:index, 'Synthetic test index', 'index', 'NSE', :source),
              (:stock, 'Synthetic test stock', 'stock', 'NSE', :source)
        """), {"index": INDEX, "stock": STOCK, "source": source})
        db.execute(text("""
            INSERT INTO market_prices (symbol, trade_date, open, high, low, close, volume, data_source_id, source_file, source_row)
            SELECT :stock, :start + n, 100, 102, 99, 101, 1000, :source, 'synthetic.csv', n + 1
            FROM generate_series(0, 69) AS n
        """), {"stock": STOCK, "start": START, "source": source})
        db.execute(text("""
            INSERT INTO corporate_actions (symbol, action_type, amount_per_share, ex_date, data_source_id, source_file)
            VALUES (:stock, 'cash_dividend', 5, :ex_date, :source, 'synthetic_actions.csv')
        """), {"stock": STOCK, "ex_date": START + timedelta(days=3), "source": source})
        db.execute(text("""
            INSERT INTO anomalies (symbol, trade_date, test, value, z_score, classification, method, source_file, source_row, methodology_version)
            VALUES (:stock, :d1, 'return_3sigma', 0.05, 4.2, 'unexplained', 'test', 'synthetic.csv', 2, 'niv-1.0.0'),
                   (:stock, :d2, 'volume_spike_3sigma_60d', 3.1, 3.5, 'explained_by_disclosure', 'test', 'synthetic.csv', 5, 'niv-1.0.0')
        """), {"stock": STOCK, "d1": START + timedelta(days=1), "d2": START + timedelta(days=4)})
        db.execute(text("""
            INSERT INTO fund_schemes (fund_id, name, category, plan, option, benchmark_note)
            VALUES (:fund, 'Synthetic test fund', 'index', 'direct', 'growth', 'test benchmark')
        """), {"fund": FUND})
        db.execute(text("""
            INSERT INTO fund_nav (fund_id, nav_date, nav, data_source_id, source_file, source_row)
            SELECT :fund, :start + n, 10 + n, :source, 'synthetic_nav.csv', n + 1 FROM generate_series(0, 4) AS n
        """), {"fund": FUND, "start": START, "source": source})

    yield create_app(Settings(database_url=URL, app_env="development", _env_file=None))

    with engine.begin() as db:
        for table in ("reports", "analysis_results", "uploaded_content"):
            db.execute(text(f"DELETE FROM {table} WHERE created_at >= :started"), {"started": started})
        for table, column in (("anomalies", "symbol"), ("corporate_actions", "symbol"), ("market_prices", "symbol")):
            db.execute(text(f"DELETE FROM {table} WHERE {column} = :stock"), {"stock": STOCK})
        db.execute(text("DELETE FROM fund_nav WHERE fund_id = :fund"), {"fund": FUND})
        db.execute(text("DELETE FROM fund_schemes WHERE fund_id = :fund"), {"fund": FUND})
        db.execute(text("DELETE FROM instruments WHERE symbol IN (:stock, :index)"), {"stock": STOCK, "index": INDEX})
    engine.dispose()


@pytest.fixture
def client(app, monkeypatch):
    # Keep independent contract cases out of each other's rate-limit windows.
    for hook in ("verify_claim", "analyze_risk", "market_returns", "market_metrics", "fund_metrics"):
        monkeypatch.setattr(engines, hook, None)
    monkeypatch.setattr(rate_limits, "RULES", {group: (1000, window) for group, (_, window) in rate_limits.RULES.items()})
    app.state.request_limits = rate_limits.RequestLimits()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def other(app):
    with TestClient(app) as client:
        yield client


def error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    return response.json()["error"]


VERIFY = {
    "claim_text": "ZZ test net profit claim", "instrument_symbol": STOCK, "metric": "net_income",
    "claimed_value": 13884, "claimed_unit": "INR_crore",
    "period": {"label": "Q2 FY27", "start": "2026-07-01", "end": "2026-09-30"},
}
RISK = {"instrument_symbol": STOCK, "from": "2025-11-26", "to": "2026-02-03"}


# --- Read routes ------------------------------------------------------------------

def test_system_status_reports_pending_engines(client):
    body = client.get("/api/v1/system/status").json()
    assert body["data"]["dataset"]["instruments"] >= 2
    assert {engine["id"]: engine["state"] for engine in body["data"]["engines"]} == {
        "E1": "degraded", "E2": "degraded", "E3": "degraded", "E4": "ready"}


def test_instruments_list_filters_and_validates(client):
    body = client.get("/api/v1/instruments", params={"type": "stock", "q": "zztest"}).json()
    assert body["data"]["count"] == 1
    item = body["data"]["items"][0]
    assert (item["symbol"], item["bars"], item["dividends_in_window"], item["sources"]) == (STOCK, 70, 1, ["yahoo_ohlcv"])
    assert client.get("/api/v1/instruments", params={"q": "%"}).json()["data"]["count"] == 0
    error(client.get("/api/v1/instruments", params={"type": "bond"}), 400, "VALIDATION_ERROR")
    error(client.get("/api/v1/instruments", params={"limit": 0}), 400, "VALIDATION_ERROR")


def test_instrument_detail(client):
    data = client.get(f"/api/v1/instruments/{STOCK}").json()["data"]
    assert data["coverage"]["bars"] == 70 and data["corporate_actions"][0]["amount_per_share"] == 5
    error(client.get("/api/v1/instruments/NOPE.NS"), 404, "NOT_FOUND")


def test_history_serves_raw_prices_and_marks_engine_fields_pending(client):
    data = client.get(f"/api/v1/market/{STOCK}/history", params={"fields": "ohlcv", "limit": 5}).json()["data"]
    assert data["count"] == 70 and len(data["series"]) == 5
    assert data["series"][3]["dividend"] == 5 and data["series"][0]["dividend"] == 0
    assert data["adjustment"]["dividends_applied"] is False
    error(client.get(f"/api/v1/market/{STOCK}/history"), 503, "DATA_UNAVAILABLE")
    error(client.get(f"/api/v1/market/{STOCK}/history", params={"fields": "ohlcv,bogus"}), 400, "VALIDATION_ERROR")
    error(client.get(f"/api/v1/market/{STOCK}/history", params={"from": "2026-01-01", "to": "2025-12-01"}),
          400, "INVALID_DATE_RANGE")
    error(client.get(f"/api/v1/market/{STOCK}/history", params={"from": "2024-01-01"}), 400, "INVALID_DATE_RANGE")


def test_metrics_wait_for_engine_then_use_it(client, monkeypatch):
    error(client.get(f"/api/v1/market/{STOCK}/metrics"), 503, "DATA_UNAVAILABLE")
    error(client.get(f"/api/v1/market/{STOCK}/metrics", params={"risk_free_rate": 0.5}), 400, "VALIDATION_ERROR")
    monkeypatch.setattr(engines, "market_metrics", lambda connection, symbol, start, end, rf: {
        "period": {"start": start, "end": end, "n_returns": 69},
        "metrics": {"sharpe": {"value": 0.5, "unit": "ratio", "risk_free_rate": rf}},
        "assumptions": [], "limitations": [], "provenance": [],
    })
    data = client.get(f"/api/v1/market/{STOCK}/metrics").json()["data"]
    assert data["symbol"] == STOCK and data["metrics"]["sharpe"]["risk_free_rate"] == 0.06


def test_funds(client):
    funds = client.get("/api/v1/funds").json()["data"]["items"]
    assert any(fund["fund_id"] == FUND and fund["nav_points"] == 5 for fund in funds)
    nav = client.get(f"/api/v1/funds/{FUND}/nav").json()["data"]
    assert nav["count"] == 5 and nav["series"][0]["nav"] == 10
    assert nav["provenance"] == {
        "primary_source": None, "history_source": "Yahoo Finance OHLCV", "reconciliation": None, "tier": "T3",
    }
    error(client.get("/api/v1/funds/000000/nav"), 404, "NOT_FOUND")
    error(client.get(f"/api/v1/funds/{FUND}/metrics"), 503, "DATA_UNAVAILABLE")


def test_anomalies(client):
    body = client.get("/api/v1/anomalies", params={"symbol": STOCK, "classification": "unexplained"}).json()
    assert body["data"]["count"] == 1 and body["data"]["items"][0]["provenance"]["source_row"] == 2
    assert body["data"]["classification_totals"]["explained_by_disclosure"] == 1
    assert "Unexplained" in body["meta"]["disclaimers"][-1]
    assert client.get("/api/v1/anomalies", params={"symbol": STOCK, "min_abs_z": 4}).json()["data"]["count"] == 1
    error(client.get("/api/v1/anomalies", params={"symbol": "NOPE.NS"}), 404, "NOT_FOUND")
    error(client.get("/api/v1/anomalies", params={"test": "bogus"}), 400, "VALIDATION_ERROR")


# --- Asynchronous routes ----------------------------------------------------------

def test_verification_job_ownership_and_pending_engine(client, other, monkeypatch):
    accepted = client.post("/api/v1/verification/analyze", json=VERIFY)
    assert accepted.status_code == 202, accepted.text
    assert "client_session" in accepted.cookies
    data = accepted.json()["data"]
    assert (data["engine"], data["status"]) == ("E1", "queued")

    # No engine yet: the job fails visibly instead of returning an invented verdict.
    error(client.get(data["poll_url"]), 503, "DATA_UNAVAILABLE")
    other.post("/api/v1/verification/analyze", json=VERIFY)  # gives `other` its own session
    error(other.get(data["poll_url"]), 403, "NOT_OWNER")
    with TestClient(client.app) as anonymous:
        error(anonymous.get(data["poll_url"]), 401, "SESSION_REQUIRED")
    error(client.get(f"/api/v1/claims/{data['analysis_id']}"), 404, "NOT_FOUND")
    token = accepted.cookies["client_session"]
    assert "HttpOnly" in accepted.headers["Set-Cookie"]
    session_id, expires, signature = token.split(".")
    with TestClient(client.app) as tampered:
        changed_signature = ("1" if signature[0] == "0" else "0") + signature[1:]
        tampered.cookies.set("client_session", f"{session_id}.{expires}.{changed_signature}")
        error(tampered.get(data["poll_url"]), 401, "SESSION_REQUIRED")
    monkeypatch.setattr(sessions, "time", lambda: int(expires))
    error(client.get(data["poll_url"]), 401, "SESSION_REQUIRED")


def test_verification_validation(client):
    error(client.post("/api/v1/verification/analyze", json={**VERIFY, "metric": "ebitda"}), 422, "UNSUPPORTED_METRIC")
    error(client.post("/api/v1/verification/analyze", json={**VERIFY, "claimed_unit": "INR_per_share"}),
          400, "VALIDATION_ERROR")
    bad_period = {**VERIFY, "period": {"label": "Q3 FY27", "start": "2026-10-01", "end": "2026-12-31"}}
    assert error(client.post("/api/v1/verification/analyze", json=bad_period), 400, "VALIDATION_ERROR")["details"][0]["field"] == "period"
    error(client.post("/api/v1/verification/analyze", json={**VERIFY, "instrument_symbol": INDEX}), 400, "VALIDATION_ERROR")
    error(client.post("/api/v1/verification/analyze", json={**VERIFY, "instrument_symbol": "NOPE.NS"}), 404, "NOT_FOUND")
    missing = error(client.post("/api/v1/verification/analyze", json={"metric": "revenue"}), 400, "VALIDATION_ERROR")
    assert {"field": "claim_text", "issue": "is required"} in missing["details"]


def test_verification_success_with_engine(client, monkeypatch):
    async def fake(database_engine, job_input):
        return {
            "outcome": {"verdict": "INCONCLUSIVE", "metric": job_input["metric"],
                        "claimed_value": job_input["claimed_value"], "filed_value": None},
            "explanation": f"Synthetic test for {job_input['instrument_symbol']}",
        }

    monkeypatch.setattr(engines, "verify_claim", fake)
    poll_url = client.post("/api/v1/verification/analyze", json=VERIFY).json()["data"]["poll_url"]
    first, second = client.get(poll_url).json()["data"], client.get(poll_url).json()["data"]
    assert first == second
    assert first["status"] == "succeeded" and STOCK in first["explanation"] and first["input_hash"].startswith("sha256:")
    assert "filed_value" in first["outcome"] and first["outcome"]["filed_value"] is None


def test_claims_accepts_json_text_and_files(client):
    text_claim = {"text": "Guaranteed 40% returns in 3 months! Act now.", "source_context": {"channel": "video"}}
    accepted = client.post("/api/v1/claims/analyze", json=text_claim)
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["data"]["upload_id"]
    error(client.get(accepted.json()["data"]["poll_url"]), 502, "UPSTREAM_AI_FAILURE")

    form = {"text": text_claim["text"], "verify_numbers": "false", "source_context": json.dumps({"channel": "news"})}
    multipart = {name: (None, value) for name, value in form.items()}
    assert client.post("/api/v1/claims/analyze", files=multipart).status_code == 202
    # The contract's form variant is multipart only.
    error(client.post("/api/v1/claims/analyze", data=form), 415, "UNSUPPORTED_MEDIA_TYPE")

    from PIL import Image
    png = io.BytesIO()
    Image.new("RGB", (8, 8)).save(png, format="PNG")
    files = {"file": ("shot.png", png.getvalue(), "image/png")}
    assert client.post("/api/v1/claims/analyze", files=files).status_code == 202

    error(client.post("/api/v1/claims/analyze", files={"file": ("shot.png", png.getvalue(), "image/jpeg")}),
          415, "UNSUPPORTED_MEDIA_TYPE")
    error(client.post("/api/v1/claims/analyze", files=files, data={"text": text_claim["text"]}), 400, "VALIDATION_ERROR")
    error(client.post("/api/v1/claims/analyze", files={"verify_numbers": (None, "maybe"), "text": (None, text_claim["text"])}),
          400, "VALIDATION_ERROR")
    error(client.post("/api/v1/claims/analyze", json={"text": "too short"}), 400, "VALIDATION_ERROR")
    error(client.post("/api/v1/claims/analyze", content=b"x", headers={"content-type": "text/plain"}),
          415, "UNSUPPORTED_MEDIA_TYPE")


def test_risk_validation_and_success(client, monkeypatch):
    error(client.post("/api/v1/risk/analyze", json={**RISK, "to": "2025-12-31"}), 422, "VALIDATION_ERROR")
    error(client.post("/api/v1/risk/analyze", json={**RISK, "include": ["astrology"]}), 400, "VALIDATION_ERROR")
    error(client.post("/api/v1/risk/analyze", json={**RISK, "benchmark_symbol": "^BSESN"}), 400, "VALIDATION_ERROR")

    async def fake(database_engine, job_input):
        assert job_input["include"][0] == "anomalies"
        return {"metrics": {"ann_volatility": 0.1}}

    monkeypatch.setattr(engines, "analyze_risk", fake)
    data = client.post("/api/v1/risk/analyze", json=RISK).json()["data"]
    assert client.get(data["poll_url"]).json()["data"]["metrics"]["ann_volatility"] == 0.1
    error(client.get(f"/api/v1/verification/{data['analysis_id']}"), 404, "NOT_FOUND")


def test_reports_require_owned_succeeded_refs(client, other, monkeypatch):
    error(other.post("/api/v1/reports/generate", json={"analysis_refs": []}), 401, "SESSION_REQUIRED")

    pending = client.post("/api/v1/risk/analyze", json=RISK).json()["data"]["analysis_id"]  # engine missing: fails
    refs = [{"engine": "E3", "analysis_id": pending}]
    error(client.post("/api/v1/reports/generate", json={"title": "ZZ test", "analysis_refs": refs}), 422, "VALIDATION_ERROR")

    async def fake_risk(database_engine, job_input):
        return {"metrics": {}}

    monkeypatch.setattr(engines, "analyze_risk", fake_risk)
    done = client.post("/api/v1/risk/analyze", json=RISK).json()["data"]["analysis_id"]
    refs = [{"engine": "E3", "analysis_id": done}]
    error(client.post("/api/v1/reports/generate", json={"title": "ZZ test", "analysis_refs": refs * 2}),
          400, "VALIDATION_ERROR")
    error(client.post("/api/v1/reports/generate", json={"analysis_refs": [{"engine": "E1", "analysis_id": done}]}),
          422, "VALIDATION_ERROR")
    other.post("/api/v1/verification/analyze", json=VERIFY)
    error(other.post("/api/v1/reports/generate", json={"analysis_refs": refs}), 403, "NOT_OWNER")

    async def defer_work(*args):
        pass

    with monkeypatch.context() as patch:
        patch.setattr(analysis_routes, "run_job", defer_work)
        accepted = client.post("/api/v1/reports/generate", json={"analysis_refs": refs})
        assert accepted.status_code == 202
        poll = other.get(accepted.json()["data"]["poll_url"])
        assert poll.status_code == 200
        pending_report = poll.json()["data"]
        assert pending_report["status"] == "queued" and pending_report["generated_at"] is None
        assert "sections" not in pending_report

    async def compose(database_engine, job_input):
        return {"sections": [{"id": "summary", "heading": "Summary", "body": "ZZ"}], "sources": [], "limitations": [],
                "numeric_guard": {"checked": True, "violations": 0}}

    monkeypatch.setattr(engines, "compose_report", compose)
    poll_url = client.post("/api/v1/reports/generate", json={"title": "ZZ test ok", "analysis_refs": refs}).json()["data"]["poll_url"]
    shared = other.get(poll_url)  # share-by-link: another session may read it
    assert shared.status_code == 200 and shared.json()["data"]["status"] == "succeeded"
    assert shared.json()["data"]["numeric_guard"]["violations"] == 0
    assert client.get(poll_url, params={"format": "html"}).status_code == 200
    monkeypatch.setattr(engines, "render_report_html", lambda report: "<p>Test report</p>")
    with TestClient(client.app) as anonymous:
        html = anonymous.get(poll_url, params={"format": "html"})
        assert html.status_code == 200 and html.headers["Content-Type"].startswith("text/html")
        assert html.text == "<p>Test report</p>"

    async def unsafe(database_engine, job_input):
        return {**await compose(database_engine, job_input), "numeric_guard": {"checked": True, "violations": 1}}

    monkeypatch.setattr(engines, "compose_report", unsafe)
    poll_url = client.post("/api/v1/reports/generate", json={"title": "ZZ test unsafe", "analysis_refs": refs}).json()["data"]["poll_url"]
    error(client.get(poll_url), 500, "INTERNAL_ERROR")


def test_registered_routes_match_contract(app):
    paths = app.openapi()["paths"]
    assert sorted((method.upper(), path) for path, ops in paths.items() for method in ops) == sorted([
        ("GET", "/health"), ("GET", "/api/v1/system/status"),
        ("GET", "/api/v1/instruments"), ("GET", "/api/v1/instruments/{symbol}"),
        ("GET", "/api/v1/market/{symbol}/history"), ("GET", "/api/v1/market/{symbol}/metrics"),
        ("GET", "/api/v1/funds"), ("GET", "/api/v1/funds/{fund_id}/nav"), ("GET", "/api/v1/funds/{fund_id}/metrics"),
        ("POST", "/api/v1/verification/analyze"), ("GET", "/api/v1/verification/{analysis_id}"),
        ("POST", "/api/v1/claims/analyze"), ("GET", "/api/v1/claims/{analysis_id}"),
        ("POST", "/api/v1/risk/analyze"), ("GET", "/api/v1/risk/{analysis_id}"),
        ("GET", "/api/v1/anomalies"),
        ("POST", "/api/v1/reports/generate"), ("GET", "/api/v1/reports/{report_id}"),
    ])


def test_identical_claim_submission_reuses_owned_upload_and_completed_analysis(client, other, monkeypatch):
    calls = []

    async def fake(database_engine, job_input, *, settings, session_id):
        calls.append(job_input["upload_id"])
        return {"output": {"claims": [], "summary": "Synthetic test response"}}

    monkeypatch.setattr(engines, "analyze_claim", fake)
    body = {"text": "Synthetic input for the duplicate claim test."}
    first = client.post("/api/v1/claims/analyze", json=body).json()["data"]
    second = client.post("/api/v1/claims/analyze", json=body).json()["data"]
    assert first == second and calls == [first["upload_id"]]
    assert client.get(first["poll_url"]).json()["data"]["status"] == "succeeded"
    third = other.post("/api/v1/claims/analyze", json=body).json()["data"]
    assert third["analysis_id"] != first["analysis_id"] and third["upload_id"] != first["upload_id"]
    error(other.get(first["poll_url"]), 403, "NOT_OWNER")
