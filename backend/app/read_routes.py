"""Synchronous read endpoints: system status, instruments, market data, funds, anomalies."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from . import engines
from .api_models import (
    DATASET_END, DATASET_START, HISTORICAL, METHODOLOGY_VERSION, NOT_ADVICE, UNEXPLAINED,
    ApiEnvelope, DateRangeQuery, PageQuery, envelope,
)
from .database import DatabaseConnection
from .errors import ApiError
from .responses import (
    AnomalyPage, FundMetrics, FundNav, FundSummary, InstrumentDetail, InstrumentSummary,
    MarketHistory, MarketMetrics, Page, SystemStatus, errors,
)


router = APIRouter()
KNOWN_LIMITATIONS = ["L1", "L3", "L4", "L5", "L10"]
HISTORY_FIELDS = {"ohlcv", "returns", "tr_index", "range"}
ENGINE_FUNCTIONS = {
    "E1": ["verify_claim"],
    "E2": ["analyze_claim"],
    "E3": ["analyze_risk", "market_returns", "market_metrics", "fund_metrics"],
    "E4": ["compose_report", "render_report_html"],
}


def unavailable(name: str) -> ApiError:
    return ApiError(503, "DATA_UNAVAILABLE", engines.unavailable_message(name))


def like_pattern(value: str) -> str:
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def require_instrument(connection: Connection, symbol: str) -> dict:
    row = connection.execute(
        text("SELECT * FROM instruments WHERE symbol = :symbol"), {"symbol": symbol}
    ).mappings().one_or_none()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "The instrument is not covered.")
    return dict(row)


def require_fund(connection: Connection, fund_id: str) -> dict:
    row = connection.execute(
        text("SELECT * FROM fund_schemes WHERE fund_id = :fund_id"), {"fund_id": fund_id}
    ).mappings().one_or_none()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "The fund is not covered.")
    return dict(row)


READ_STATUSES = (400, 404, 429, 500, 503)
READ_ERRORS = errors(*READ_STATUSES)


@router.get("/system/status", response_model=ApiEnvelope[SystemStatus], responses=READ_ERRORS)
def system_status(request: Request, connection: DatabaseConnection) -> dict:
    counts = connection.execute(text("""
        SELECT
            (SELECT count(*) FROM instruments) AS instruments,
            (SELECT count(*) FROM fund_schemes) AS funds,
            (SELECT count(*) FROM company_documents) AS documents,
            (SELECT count(*) FROM anomalies) AS anomaly_flags,
            COALESCE((SELECT jsonb_array_length(output -> 'rows') FROM analysis_results
                      WHERE engine = 'E1' AND analysis_type = 'reconciliation' AND methodology_version = :version
                        AND session_id = CAST('00000000-0000-0000-0000-000000000000' AS uuid)
                        AND status = 'succeeded'), 0) AS reconciliation_rows
    """), {"version": METHODOLOGY_VERSION}).mappings().one()
    if counts["instruments"] == 0:
        raise ApiError(503, "DATA_UNAVAILABLE", "The research dataset has not been loaded.")

    engine_states = []
    for engine_id, names in ENGINE_FUNCTIONS.items():
        missing = [name for name in names if getattr(engines, name) is None]
        note = "; ".join(f"{name}: {engines.unavailable_message(name)}" for name in missing)
        if not missing and not counts["reconciliation_rows"] and engine_id in {"E1", "E3"}:
            note = "The research seed has not been loaded."
        if engine_id == "E2" and not missing:
            settings = request.app.state.settings
            note = (
                "User-supplied inputs only. The approved public corpus has not been evaluated."
                if settings.claim_provider_configured else f"{settings.claim_provider_name} has not been configured."
            )
        engine_states.append({
            "id": engine_id,
            "state": "degraded" if note else "ready",
            "note": note or None,
        })
    return envelope(request, {
        "dataset": {
            "window_start": DATASET_START, "window_end": DATASET_END, **counts,
            "methodology_version": METHODOLOGY_VERSION,
        },
        "engines": engine_states,
        "known_limitations": KNOWN_LIMITATIONS,
    })


@router.get("/instruments", response_model=ApiEnvelope[Page[InstrumentSummary]], responses=READ_ERRORS)
def list_instruments(
    request: Request,
    connection: DatabaseConnection,
    paging: PageQuery,
    instrument_type: Annotated[Literal["stock", "index"] | None, Query(alias="type")] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> dict:
    rows = connection.execute(text("""
        SELECT
            i.symbol, i.name, i.instrument_type::text, i.currency,
            c.min_date AS coverage_start, c.max_date AS coverage_end, c.bar_count AS bars,
            (SELECT count(*) FROM corporate_actions a
             WHERE a.symbol = i.symbol AND a.action_type = 'cash_dividend'
               AND a.ex_date BETWEEN :start AND :end) AS dividends_in_window,
            ARRAY(
                SELECT DISTINCT s.code FROM data_sources s
                WHERE s.id IN (SELECT data_source_id FROM market_prices WHERE symbol = i.symbol
                               UNION SELECT data_source_id FROM corporate_actions WHERE symbol = i.symbol)
                ORDER BY s.code
            ) AS sources,
            count(*) OVER () AS total
        FROM instruments AS i JOIN v_coverage AS c USING (symbol)
        WHERE (CAST(:type AS text) IS NULL OR i.instrument_type::text = :type)
          AND (CAST(:q AS text) IS NULL OR i.symbol ILIKE :q OR i.name ILIKE :q)
        ORDER BY i.symbol
        LIMIT :limit OFFSET :offset
    """), {
        "start": DATASET_START, "end": DATASET_END, "type": instrument_type,
        "q": like_pattern(q) if q else None, "limit": paging.limit, "offset": paging.offset,
    }).mappings().all()
    items = [{key: value for key, value in row.items() if key != "total"} for row in rows]
    return envelope(request, {"items": items, "count": rows[0]["total"] if rows else 0}, NOT_ADVICE)


@router.get("/instruments/{symbol}", response_model=ApiEnvelope[InstrumentDetail], responses=READ_ERRORS)
def get_instrument(symbol: str, request: Request, connection: DatabaseConnection) -> dict:
    instrument = require_instrument(connection, symbol)
    coverage = connection.execute(
        text("SELECT min_date, max_date, bar_count FROM v_coverage WHERE symbol = :symbol"), {"symbol": symbol}
    ).mappings().one()
    actions = connection.execute(text("""
        SELECT a.action_type::text AS type, a.amount_per_share, a.ex_date, s.tier::text AS source_tier
        FROM corporate_actions AS a JOIN data_sources AS s ON s.id = a.data_source_id
        WHERE a.symbol = :symbol ORDER BY a.ex_date
    """), {"symbol": symbol}).mappings().all()
    issues = connection.execute(text("""
        WITH archived AS (
            SELECT issue ->> 'issue' AS note, issue ->> 'file' AS file, issue ->> 'row' AS line
            FROM analysis_results CROSS JOIN LATERAL jsonb_array_elements(output -> 'rows') AS issue
            WHERE engine = 'E1' AND analysis_type = 'data_quality' AND methodology_version = :version
              AND session_id = CAST('00000000-0000-0000-0000-000000000000' AS uuid) AND status = 'succeeded'
              AND split_part(issue ->> 'file', '_price_history_', 1) = :symbol
        )
        SELECT note FROM archived
        UNION
        SELECT DISTINCT data_quality_note FROM anomalies
        WHERE symbol = :symbol AND data_quality_note IS NOT NULL
          AND NOT EXISTS (SELECT FROM archived WHERE file = source_file AND line = source_row::text)
        ORDER BY 1
    """), {"symbol": symbol, "version": METHODOLOGY_VERSION}).scalars().all()
    source = connection.execute(text("""
        SELECT id AS data_source_id, name, tier::text, retrieved_at FROM data_sources WHERE id = :id
    """), {"id": instrument["data_source_id"]}).mappings().one_or_none()
    return envelope(request, {
        "symbol": instrument["symbol"],
        "name": instrument["name"],
        "instrument_type": instrument["instrument_type"],
        "currency": instrument["currency"],
        "benchmark_symbol": instrument["benchmark_symbol"],
        "coverage": {"start": coverage["min_date"], "end": coverage["max_date"], "bars": coverage["bar_count"]},
        "price_basis": "close, unadjusted; total-return computed with dividends",
        "corporate_actions": [dict(action) for action in actions],
        "data_quality_issues": list(issues),
        "source": dict(source) if source else None,
    }, NOT_ADVICE)


@router.get("/market/{symbol}/history", response_model=ApiEnvelope[MarketHistory], responses=READ_ERRORS)
def market_history(
    symbol: str,
    request: Request,
    connection: DatabaseConnection,
    period: DateRangeQuery,
    paging: PageQuery,
    fields: Annotated[str, Query(max_length=100)] = "ohlcv,returns,tr_index,range",
) -> dict:
    requested = {field.strip() for field in fields.split(",") if field.strip()}
    if not requested or not requested <= HISTORY_FIELDS:
        raise ApiError(400, "VALIDATION_ERROR", "The request contains invalid fields.",
                       details=[{"field": "fields", "issue": "has an invalid value"}])
    instrument = require_instrument(connection, symbol)
    derived = requested - {"ohlcv"}
    if derived and engines.market_returns is None:
        raise unavailable("market_returns")

    rows = connection.execute(text("""
        SELECT p.trade_date AS date, p.open, p.high, p.low, p.close, p.volume,
               COALESCE(a.amount_per_share, 0) AS dividend, p.source_file, count(*) OVER () AS total
        FROM market_prices AS p
        LEFT JOIN corporate_actions AS a
          ON a.symbol = p.symbol AND a.ex_date = p.trade_date AND a.action_type = 'cash_dividend'
        WHERE p.symbol = :symbol AND p.adjustment_status = 'raw' AND p.trade_date BETWEEN :start AND :end
        ORDER BY p.trade_date
        LIMIT :limit OFFSET :offset
    """), {"symbol": symbol, "start": period.start, "end": period.end,
           "limit": paging.limit, "offset": paging.offset}).mappings().all()
    splits = connection.execute(text("""
        SELECT count(*) FROM corporate_actions
        WHERE symbol = :symbol AND action_type IN ('split', 'bonus') AND ex_date BETWEEN :start AND :end
    """), {"symbol": symbol, "start": period.start, "end": period.end}).scalar_one()

    returns = engines.market_returns(connection, symbol, period.start, period.end) if derived else {}
    keys = {"returns": ("ret_tr_simple", "ret_tr_log"), "tr_index": ("tr_index",), "range": ("range_pct",)}
    series = []
    for row in rows:
        point = {"date": row["date"]}
        if "ohlcv" in requested:
            point.update({key: row[key] for key in ("open", "high", "low", "close", "volume", "dividend")})
        for field in derived:
            point.update({key: returns.get(row["date"], {}).get(key) for key in keys[field]})
        series.append(point)

    return envelope(request, {
        "symbol": symbol,
        "currency": instrument["currency"],
        "adjustment": {
            "dividends_applied": bool(derived) and instrument["instrument_type"] == "stock",
            "splits_in_window": splits,
            "basis": ("NIFTY 50 price index" if instrument["instrument_type"] == "index" else "simple total return on ex-date")
                     if derived else "raw close, unadjusted",
        },
        "series": series,
        "count": rows[0]["total"] if rows else 0,
        "source_file": rows[0]["source_file"] if rows else None,
    }, NOT_ADVICE, HISTORICAL)


@router.get("/market/{symbol}/metrics", response_model=ApiEnvelope[MarketMetrics], responses=errors(*READ_STATUSES, 422))
def market_metrics(
    symbol: str,
    request: Request,
    connection: DatabaseConnection,
    period: DateRangeQuery,
    risk_free_rate: Annotated[float, Query(ge=0, le=0.20)] = 0.06,
) -> dict:
    require_instrument(connection, symbol)
    if engines.market_metrics is None:
        raise unavailable("market_metrics")
    result = engines.market_metrics(connection, symbol, period.start, period.end, risk_free_rate)
    return envelope(request, {"symbol": symbol, **result}, NOT_ADVICE, HISTORICAL)


@router.get("/funds", response_model=ApiEnvelope[Page[FundSummary]], responses=READ_ERRORS)
def list_funds(request: Request, connection: DatabaseConnection) -> dict:
    rows = connection.execute(text("""
        SELECT f.fund_id, f.name, f.category, f.plan, f.option,
               min(n.nav_date) AS nav_start_date, max(n.nav_date) AS nav_end_date,
               count(n.id) AS nav_points, f.benchmark_symbol AS benchmark, f.benchmark_note
        FROM fund_schemes AS f LEFT JOIN fund_nav AS n USING (fund_id)
        GROUP BY f.fund_id ORDER BY f.fund_id
    """)).mappings().all()
    return envelope(request, {"items": [dict(row) for row in rows], "count": len(rows)}, NOT_ADVICE)


@router.get("/funds/{fund_id}/nav", response_model=ApiEnvelope[FundNav], responses=READ_ERRORS)
def fund_nav(
    fund_id: str, request: Request, connection: DatabaseConnection, period: DateRangeQuery, paging: PageQuery,
) -> dict:
    fund = require_fund(connection, fund_id)
    params = {"fund_id": fund_id, "start": period.start, "end": period.end}
    rows = connection.execute(text("""
        SELECT nav_date AS date, nav, count(*) OVER () AS total FROM fund_nav
        WHERE fund_id = :fund_id AND nav_date BETWEEN :start AND :end
        ORDER BY nav_date LIMIT :limit OFFSET :offset
    """), {**params, "limit": paging.limit, "offset": paging.offset}).mappings().all()
    sources = connection.execute(text("""
        SELECT DISTINCT s.name, s.tier::text
        FROM fund_nav AS n JOIN data_sources AS s ON s.id = n.data_source_id
        WHERE n.fund_id = :fund_id AND n.nav_date BETWEEN :start AND :end
        ORDER BY s.name
    """), params).mappings().all()
    primary = connection.execute(text("""
        SELECT name FROM data_sources WHERE id = :source_id AND code = 'amfi_snapshot'
    """), {"source_id": fund["data_source_id"]}).scalar_one_or_none()
    tiers = {source["tier"] for source in sources}
    reconciliation = None
    if primary:
        tiers.add("T2")
        official_date = fund["official_nav_date"]
        if official_date and period.start <= official_date <= period.end:
            historical = connection.execute(text("""
                SELECT nav FROM fund_nav WHERE fund_id = :fund_id AND nav_date = :official_date
            """), {"fund_id": fund_id, "official_date": official_date}).scalar_one_or_none()
            if historical is not None:
                official = fund["official_nav"]
                if official is not None:
                    reconciliation = (f"AMFI NAV {official.normalize():f} and MFAPI NAV {historical.normalize():f} "
                                      f"on {official_date} ({fund['official_nav_source']}).")
    return envelope(request, {
        "fund_id": fund_id,
        "currency": "INR",
        "units": "NAV per unit",
        "series": [{"date": row["date"], "nav": row["nav"]} for row in rows],
        "count": rows[0]["total"] if rows else 0,
        "provenance": {
            "primary_source": primary,
            "history_source": ", ".join(source["name"] for source in sources) or None,
            "reconciliation": reconciliation,
            "tier": "/".join(sorted(tiers)) or None,
        },
    }, NOT_ADVICE, HISTORICAL)


@router.get("/funds/{fund_id}/metrics", response_model=ApiEnvelope[FundMetrics], responses=errors(*READ_STATUSES, 422))
def fund_metrics(fund_id: str, request: Request, connection: DatabaseConnection, period: DateRangeQuery) -> dict:
    require_fund(connection, fund_id)
    if engines.fund_metrics is None:
        raise unavailable("fund_metrics")
    result = engines.fund_metrics(connection, fund_id, period.start, period.end)
    return envelope(request, {"fund_id": fund_id, **result}, NOT_ADVICE, HISTORICAL)


@router.get("/anomalies", response_model=ApiEnvelope[AnomalyPage], responses=READ_ERRORS)
def list_anomalies(
    request: Request,
    connection: DatabaseConnection,
    period: DateRangeQuery,
    paging: PageQuery,
    symbol: str | None = None,
    test: Literal["return_3sigma", "volume_spike_3sigma_60d", "range_outlier_3sigma"] | None = None,
    classification: Literal["explained_by_disclosure", "explained_by_corporate_action", "unexplained", "n_a"] | None = None,
    min_abs_z: Annotated[float, Query(ge=0)] = 0,
) -> dict:
    if symbol is not None:
        require_instrument(connection, symbol)
    params = {"symbol": symbol, "test": test, "start": period.start, "end": period.end, "min_abs_z": min_abs_z}
    # Totals use every filter except `classification`, so the client can show the split.
    filters = """
        (CAST(:symbol AS text) IS NULL OR symbol = :symbol)
        AND (CAST(:test AS text) IS NULL OR test::text = :test)
        AND trade_date BETWEEN :start AND :end AND abs(z_score) >= :min_abs_z
    """
    rows = connection.execute(text(f"""
        SELECT id AS anomaly_id, symbol, trade_date AS date, test::text, value, z_score,
               classification::text, explanation, disclosure_ref, ex_date_ref, data_quality_note,
               source_file, source_row, count(*) OVER () AS total
        FROM anomalies
        WHERE {filters} AND (CAST(:classification AS text) IS NULL OR classification::text = :classification)
        ORDER BY trade_date DESC, symbol, test
        LIMIT :limit OFFSET :offset
    """), {**params, "classification": classification,
           "limit": paging.limit, "offset": paging.offset}).mappings().all()
    totals = dict(connection.execute(text(f"""
        SELECT classification::text, count(*) FROM anomalies WHERE {filters} GROUP BY classification
    """), params).all())

    items = []
    for row in rows:
        item = {key: value for key, value in row.items() if key not in {"source_file", "source_row", "total"}}
        item["provenance"] = {"source_file": row["source_file"], "source_row": row["source_row"]}
        items.append(item)
    return envelope(request, {
        "items": items,
        "count": rows[0]["total"] if rows else 0,
        "classification_totals": {
            name: totals.get(name, 0)
            for name in ("explained_by_disclosure", "explained_by_corporate_action", "unexplained", "n_a")
        },
    }, NOT_ADVICE, UNEXPLAINED)
