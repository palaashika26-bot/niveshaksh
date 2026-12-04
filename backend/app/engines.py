"""Engine integration points.

E1 and E3 use the seeded research. E2 processes user uploads. E4 composes stored results.
Routes look up pending hooks at call time and surface 503 `DATA_UNAVAILABLE`.

Asynchronous work (`async (database_engine, job_input) -> dict`), stored as the job result:
    verify_claim    E1  job_input = the validated /verification/analyze body
    analyze_claim   E2  job_input = {"upload_id", "input_type", "source_context", "verify_numbers"}
                        settings and session_id are runtime keyword arguments. Returns result columns and claim artifacts.
    analyze_risk    E3  job_input = the validated /risk/analyze body
    compose_report  E4  job_input = {"report_id", "analysis_refs": [{"engine", "analysis_id"}], "sections"};
                        the refs are owned and succeeded; must return the fields of
                        `api_models.ReportOutput` (stored as the report's result)

Synchronous read models (`(connection, ...) -> dict | list`):
    market_returns(connection, symbol, start, end) -> {date: {"ret_tr_simple", "ret_tr_log", "tr_index", "range_pct"}}
    market_metrics(connection, symbol, start, end, risk_free_rate) -> {"period", "metrics", "assumptions", "limitations", "provenance"}
    fund_metrics(connection, fund_id, start, end) -> {"name", "period", "metrics", "limitations"}
    render_report_html(report_row) -> str
"""

from .claim_analysis import analyze_claim
from .investor_reports import compose_report, render_report_html
from .risk import analyze_risk, fund_metrics, market_metrics, market_returns
from .verification import verify_claim


PENDING_PHASE = {
    "verify_claim": "Engine 1 (Phase 4)",
    "analyze_claim": "Engine 2 (Phase 5)",
    "analyze_risk": "Engine 3 (Phase 4)",
    "compose_report": "Engine 4 (Phase 5)",
    "market_returns": "Engine 3 (Phase 4)",
    "market_metrics": "Engine 3 (Phase 4)",
    "fund_metrics": "Engine 3 (Phase 4)",
    "render_report_html": "Engine 4 (Phase 5)",
}


def unavailable_message(name: str) -> str:
    return f"{PENDING_PHASE[name]} is not available yet."
