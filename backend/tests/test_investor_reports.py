from copy import deepcopy
from datetime import UTC, datetime
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4, uuid5, NAMESPACE_URL

import pytest
from fastapi.testclient import TestClient

from app.api_models import HISTORICAL, NOT_ADVICE, ReportOutput
from app.config import Settings
from app.investor_reports import Analysis, Fact, Sentence, build_report, load_analyses, render_section, validate_report
from app.jobs import JobFailure
from app.main import create_app
from app.research_seed import research_files


@pytest.fixture
def tcs_analyses():
    archive = Path(__file__).resolve().parents[3] / "Niveshaksh_dataset_2026-11-27.zip"
    if not archive.is_file():
        pytest.skip("Requires the local research archive")
    with research_files(archive) as files:
        revenue = next(row for row in files.csv("results/reconciliation.csv")
                       if (row["ticker"], row["quarter"], row["metric"]) == ("TCS.NS", "Q2 FY27", "revenue"))
        risk = next(row for row in files.csv("results/risk_metrics.csv") if row["ticker"] == "TCS.NS")
        documents = json.loads(files.read("doc/datasetB/documents/document_manifest.json"))
        document = next(item for item in documents if revenue["filed_document"].endswith(item["file"]))
    e1 = Analysis(uuid4(), "E1", {
        "outcome": {"verdict": "SUPPORTED", "metric": "revenue", "claimed_unit": "INR_crore",
                    "claimed_value": float(revenue["vendor_value"]), "filed_value": float(revenue["filed_value"]),
                    "difference": 0, "tolerance": {"absolute": 0.5, "unit": "INR_crore"}},
        "evidence": [{"document_id": str(uuid5(NAMESPACE_URL, document["sha256"])),
                      "title": document["file"], "page": int(revenue["filed_location"][2:]),
                      "line_item": revenue["filed_line_item"], "source_url": document["source_url"], "sha256": document["sha256"]}],
    }, {"instrument_symbol": "TCS.NS", "basis": "consolidated",
        "period": {"label": "Q2 FY27", "start": "2026-07-01", "end": "2026-09-30"}})
    e3 = Analysis(uuid4(), "E3", {
        "period": {"start": risk["start_date"], "end": risk["end_date"]},
        "metrics": {"total_return": float(risk["total_return"]), "ann_volatility": float(risk["ann_vol"]),
                    "max_drawdown": float(risk["max_drawdown"])},
        "limitations": [{"id": "L4", "text": "The benchmark is a price index and omits dividends."}],
        "provenance": [{"tier": "T3", "file": risk["source_file"]}],
    }, {"instrument_symbol": "TCS.NS", "benchmark_symbol": "^NSEI"})
    return e1, e3


def test_tcs_report_binds_revenue_and_negative_total_return_to_their_sources(tcs_analyses):
    section_ids = ["claim_assessment", "historical_performance", "risk", "limitations", "sources"]
    result = build_report(tcs_analyses, section_ids)
    assert result == build_report(tcs_analyses, section_ids)
    assert ReportOutput.model_validate(result).numeric_guard.violations == 0
    claims, performance, risk, limitations, sources = result["sections"]
    assert all(token in claims["body"] for token in ("73,188 INR crore", "Q2 FY27", "2026-09-30", "page 8"))
    assert claims["evidence_refs"][0].endswith("/p8")
    assert performance["evidence_refs"] == risk["evidence_refs"] == []
    assert all(token in performance["body"] for token in ("-12.98%", "dividend-adjusted", "2025-11-26", "2026-11-26", "NIFTY 50 price index"))
    assert "30.89%" in risk["body"] and "-38.50%" in risk["body"]
    assert "omits dividends" in limitations["body"]
    assert claims["evidence_refs"][0] in sources["evidence_refs"]


def test_numeric_and_citation_guard_rejects_misattributed_or_changed_facts():
    ref = "document:fixture/p8"
    amount = Fact("E1.outcome.filed_value", "73,188 INR crore", (ref,))
    risk = Fact("E3.metrics.total_return", "-12.98%")
    plan = [("claim_assessment", [Sentence("The filed amount was {}.", (amount,))], "SUPPORTED"),
            ("historical_performance", [Sentence("The total return was {}.", (risk,))], None)]
    valid = [render_section(*item) for item in plan]
    assert len(validate_report(valid, plan, {ref: {}})) == 64
    for text in ("The total return was +12.98%.", "The total return was 73,188 INR crore."):
        changed = deepcopy(valid)
        changed[1]["body"] = text
        with pytest.raises(JobFailure, match="INTERNAL_ERROR"):
            validate_report(changed, plan, {ref: {}})
    changed = deepcopy(valid)
    changed[1]["evidence_refs"] = [ref]
    with pytest.raises(JobFailure, match="INTERNAL_ERROR"):
        validate_report(changed, plan, {ref: {}})
    with pytest.raises(JobFailure, match="INTERNAL_ERROR"):
        validate_report(valid, plan, {})


def test_decisive_claim_requires_evidence_and_missing_sections_stay_visible(tcs_analyses):
    e1, e3 = tcs_analyses
    original = deepcopy(e1.output)
    e1.output["evidence"] = []
    with pytest.raises(JobFailure, match="INTERNAL_ERROR"):
        build_report([e1], ["claim_assessment"])
    e1.output.update(original)
    e1_only = build_report([e1], ["risk"])
    assert e1_only["sections"][0]["body"] == "Risk metrics are unavailable in the selected results."
    e3_only = build_report([e3], ["risk"])
    assert e3_only["limitations"] and e3_only["sources"]


def test_worker_rechecks_the_persisted_report_references():
    owner_analysis_id, report_id = uuid4(), uuid4()
    ref = {"analysis_id": str(owner_analysis_id), "engine": "E3"}
    row = {"id": owner_analysis_id, "engine": "E3", "output": {}, "input_refs": {}, "analysis_refs": [ref]}

    def execute(statement):
        sql = str(statement)
        assert "analysis_results.session_id = reports.session_id" in sql
        assert "reports.status" in sql and "analysis_results.status" in sql
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))

    connection = SimpleNamespace(execute=execute)
    rows = [row]
    assert load_analyses(connection, report_id, [ref])[0].id == owner_analysis_id
    for rows in ([], [{**row, "engine": "E1"}], [{**row, "analysis_refs": [{**ref, "analysis_id": str(uuid4())}]}]):
        with pytest.raises(JobFailure, match="VALIDATION_ERROR"):
            load_analyses(connection, report_id, [ref])


def test_unlisted_report_json_and_safe_print_html_use_the_same_body(tcs_analyses, monkeypatch):
    from app import analysis_routes
    from app.database import get_database

    result = build_report(tcs_analyses, ["claim_assessment", "historical_performance"])
    record = {**result, "id": uuid4(), "status": "succeeded", "title": '<script>alert("x")</script>',
              "completed_at": datetime(2026, 12, 3, tzinfo=UTC), "methodology_version": "niv-1.0.0",
              "disclaimers": [NOT_ADVICE, HISTORICAL]}
    row = SimpleNamespace(**record, _asdict=lambda: record)
    monkeypatch.setattr(analysis_routes, "read_job", lambda *args: row)
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[get_database] = lambda: object()
    path = f"/api/v1/reports/{record['id']}"
    with TestClient(app) as anonymous:
        structured = anonymous.get(path)
        html = anonymous.get(path, params={"format": "html"})
        repeated = anonymous.get(path, params={"format": "html"})
    assert structured.status_code == html.status_code == 200
    assert structured.json()["data"]["numeric_guard"] == {"checked": True, "violations": 0}
    assert "-12.98%" in structured.json()["data"]["sections"][1]["body"] and "-12.98%" in html.text
    assert html.text == repeated.text and "@media print" in html.text
    assert "<script>" not in html.text and "&lt;script&gt;" in html.text
    assert "omits dividends" in html.text and NOT_ADVICE in html.text
    assert "frame-ancestors 'none'" in html.headers["Content-Security-Policy"]
