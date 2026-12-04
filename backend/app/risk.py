"""Load PostgreSQL series and apply the study's deterministic risk calculations."""

from asyncio import to_thread
from collections.abc import Mapping
from datetime import date
from math import isfinite
from numbers import Integral, Real
from urllib.parse import urlencode

import pandas as pd
from sqlalchemy import text

from .api_models import DATASET_END, DATASET_START, METHODOLOGY_VERSION
from .errors import ApiError
from .jobs import JobFailure
from .research_core import evidence, risk_return


INDEX = risk_return.INDEX
MIN_RETURNS = 60
BAR_FIELDS = ("date", "close", "high", "low", "volume", "source_file", "data_source_id", "tier")
HISTORY_FIELDS = ("ret_tr_simple", "ret_tr_log", "tr_index", "range_pct")
CORE_METRICS = ("ann_volatility", "sharpe", "sharpe_rf0", "beta", "var_95_1d_historical", "var_95_1d_parametric")
RISK_GROUPS = {
    "returns": ("price_return", "total_return"), "volatility": ("ann_volatility",),
    "sharpe": ("sharpe", "sharpe_rf0"), "beta": ("beta",), "drawdown": ("max_drawdown",),
    "var": ("var_95_1d_historical", "var_95_1d_parametric"),
}


def finite(value):
    return float(value) if isfinite(value) else None


def limitations():
    return [
        {"id": "L1", "text": "The study covers one year and one market regime."},
        {"id": "L4", "text": "The NIFTY 50 price index omits dividend reinvestment and includes the covered stocks."},
        {"id": "L5", "text": "Dividend ex-dates come from a secondary source and include unverified dates."},
    ]


def assumptions(rate):
    return [
        {"id": "A1", "text": f"Risk-free rate: {rate:.2%} annually, assumed flat and divided by 252."},
        {"id": "A2", "text": "252 trading days per year."},
        {"id": "A3", "text": "Cash dividends are reinvested at the ex-date close."},
        {"id": "A4", "text": "Benchmark: NIFTY 50 price index."},
    ]


def load_market(connection, symbol, start, end):
    params = {"symbol": symbol, "start": start, "end": end}
    rows = connection.execute(text("""
        SELECT p.trade_date AS date, p.close, p.high, p.low, p.volume, p.source_file, p.data_source_id, s.tier::text
        FROM market_prices AS p JOIN data_sources AS s ON s.id = p.data_source_id
        WHERE p.symbol = :symbol AND p.adjustment_status = 'raw' AND p.trade_date BETWEEN :start AND :end
        ORDER BY p.trade_date
    """), params).mappings().all()
    if not rows:
        return pd.DataFrame(columns=[*BAR_FIELDS, "dividend", *HISTORY_FIELDS]), []
    bars = pd.DataFrame([dict(row) for row in rows], columns=BAR_FIELDS)
    for column in ("high", "low", "close"):
        bars[column] = bars[column].astype(float)
    bars["date"] = pd.to_datetime(bars["date"])

    actions = connection.execute(text("""
        SELECT a.action_type::text, a.ex_date, a.amount_per_share, a.data_source_id, a.source_file, s.tier::text
        FROM corporate_actions AS a JOIN data_sources AS s ON s.id = a.data_source_id
        WHERE a.symbol = :symbol AND a.ex_date BETWEEN :start AND :end ORDER BY a.ex_date
    """), params).mappings().all()
    if any(action["action_type"] in {"split", "bonus"} for action in actions):
        raise ApiError(503, "DATA_UNAVAILABLE", "The research calculation requires an approved split-adjusted series for this period.")
    dividends = pd.DataFrame.from_records(
        [(action["ex_date"], float(action["amount_per_share"])) for action in actions
         if action["action_type"] == "cash_dividend" and symbol != INDEX],
        columns=["ex_date", "amount_per_share_inr"],
    )
    dividends["ex_date"] = pd.to_datetime(dividends["ex_date"])
    dividends["amount_per_share_inr"] = dividends["amount_per_share_inr"].astype(float)
    provenance = [{"data_source_id": source_id, "tier": tier, "file": file} for source_id, tier, file in dict.fromkeys(
        (row["data_source_id"], row["tier"], row["source_file"]) for row in [*rows, *actions]
    )]
    return risk_return.add_returns(bars, dividends), provenance


def market_returns(connection, symbol, start, end):
    bars, _ = load_market(connection, symbol, start, end)
    return {row.date.date(): {field: finite(getattr(row, field)) for field in HISTORY_FIELDS}
            for row in bars.itertuples(index=False)}


def require_overlap(stock, benchmark):
    if stock.empty or benchmark.empty:
        raise ApiError(503, "DATA_UNAVAILABLE", "The period lacks a price history for the instrument or benchmark.")
    left = stock.set_index("date")["ret_tr_simple"].dropna()
    right = benchmark.set_index("date")["ret_tr_simple"].dropna()
    common = left.index.intersection(right.index)
    if len(common) < MIN_RETURNS:
        raise ApiError(422, "VALIDATION_ERROR", "The period must contain at least 60 returns shared with the NIFTY benchmark.")
    return left.loc[common], right.loc[common]


def market_metrics(connection, symbol, start, end, risk_free_rate):
    stock, provenance = load_market(connection, symbol, start, end)
    benchmark, index_sources = load_market(connection, INDEX, start, end) if symbol != INDEX else (stock, [])
    left, right = require_overlap(stock, benchmark)
    raw = dict(zip(CORE_METRICS, risk_return.risk_metrics(left, right, risk_free_rate), strict=True))
    levels = stock.set_index("date")["tr_index"]
    raw["max_drawdown"], peak, trough = risk_return.max_drawdown(levels)
    raw["price_return"] = stock["close"].iloc[-1] / stock["close"].iloc[0] - 1
    raw["total_return"] = levels.iloc[-1] / levels.iloc[0] - 1
    metrics = {key: {"value": finite(value), "unit": "ratio"} for key, value in raw.items()}
    metrics["sharpe"]["risk_free_rate"] = risk_free_rate
    metrics["beta"]["benchmark"] = INDEX
    metrics["max_drawdown"].update(peak_date=peak.date().isoformat(), trough_date=trough.date().isoformat())
    metrics["total_return"]["note"] = "NIFTY 50 price index" if symbol == INDEX else "Dividend-adjusted total return"
    for key in ("var_95_1d_historical", "var_95_1d_parametric"):
        metrics[key]["direction"] = "loss_positive"
    for metric in metrics.values():
        if metric["value"] is None:
            metric["note"] = "Undefined for this sample."
    return {
        "period": {"start": stock["date"].iloc[0].date().isoformat(), "end": stock["date"].iloc[-1].date().isoformat(),
                   "n_returns": len(left), "trading_days_per_year": risk_return.TDAYS},
        "metrics": metrics, "assumptions": assumptions(risk_free_rate), "limitations": limitations(),
        "provenance": [*provenance, *(source for source in index_sources if source not in provenance)],
    }


def fund_metrics(connection, fund_id, start, end):
    rows = connection.execute(text("""
        SELECT n.nav_date, n.nav, s.name
        FROM fund_nav AS n JOIN fund_schemes AS s USING (fund_id)
        WHERE n.fund_id = :fund_id AND n.nav_date BETWEEN :start AND :end ORDER BY n.nav_date
    """), {"fund_id": fund_id, "start": start, "end": end}).mappings().all()
    benchmark, _ = load_market(connection, INDEX, start, end)
    if not rows or benchmark.empty:
        raise ApiError(503, "DATA_UNAVAILABLE", "The period lacks a NAV history or benchmark price history.")
    nav = pd.Series([float(row["nav"]) for row in rows], index=pd.to_datetime([row["nav_date"] for row in rows]))
    prices = benchmark.set_index("date")["close"]
    common = nav.index.intersection(prices.index)
    if len(common) < 60:
        raise ApiError(422, "VALIDATION_ERROR", "The fund and benchmark must share at least 60 dates.")
    raw = risk_return.fund_statistics(nav.loc[common], prices.loc[common])
    names = {
        "fund_return": "fund_return", "nifty_price_return": "benchmark_return", "fund_minus_nifty_PR": "excess_vs_price_index",
        "tracking_error_ann_vs_PR": "tracking_error_ann", "beta_vs_nifty": "beta", "correlation_vs_nifty": "correlation",
        "fund_vol_ann": "fund_volatility_ann",
    }
    metrics = {names[field]: {"value": finite(value), "unit": "ratio"} for field, value in raw.items()}
    metrics["benchmark_return"].update(benchmark=INDEX, benchmark_type="price_index")
    return {
        "name": rows[0]["name"], "period": {"start": common[0].date().isoformat(), "end": common[-1].date().isoformat(),
                                           "common_days": len(common)},
        "metrics": metrics, "limitations": [
            {"id": "L4", "text": "This comparison uses the NIFTY 50 price index. The total-return index was not collected."},
            {"id": "L12", "text": "Portfolio holdings were not collected. Beta describes the observed sample."},
        ],
    }


def anomaly_summary(connection, symbol, start, end):
    counts = dict(connection.execute(text("""
        SELECT test::text, count(*) FROM anomalies
        WHERE symbol = :symbol AND trade_date BETWEEN :start AND :end AND methodology_version = :version GROUP BY test
    """), {"symbol": symbol, "start": start, "end": end, "version": METHODOLOGY_VERSION}).all())
    query = urlencode({"symbol": symbol, "from": start, "to": end})
    return {"count": sum(counts.values()), "by_test": counts, "items_url": f"/api/v1/anomalies?{query}"}


def json_record(row: Mapping) -> dict:
    def value(item):
        if pd.isna(item):
            return None
        if isinstance(item, date):
            return item.isoformat()
        if isinstance(item, Integral):
            return int(item)
        if isinstance(item, Real):
            return finite(item)
        return item

    return {key: value(item) for key, item in row.items()}


def event_summary(connection, symbol, start, end, window):
    spec = ((0, 1), (-window["pre"], window["post"]))
    windows = [f"({pre:+d},{post:+d})" for pre, post in spec]
    if symbol == INDEX:
        return {"events": 0, "windows": windows, "items": []}
    rows = connection.execute(text("""
        SELECT output -> 'rows' AS events FROM analysis_results
        WHERE engine = 'E3' AND analysis_type = 'event_study' AND status = 'succeeded'
          AND session_id = CAST('00000000-0000-0000-0000-000000000000' AS uuid) AND methodology_version = :version
    """), {"version": METHODOLOGY_VERSION}).scalar_one_or_none() or []
    event_keys = {(row["event"], row["announcement_date"], row["date_source"]) for row in rows if row["ticker"] == symbol}
    events = [(symbol, label, day, source) for label, day, source in sorted(event_keys)
              if day and start <= date.fromisoformat(day) <= end]
    missing = [(symbol, label) for label, day, _ in sorted(event_keys) if not day]
    stock, _ = load_market(connection, symbol, DATASET_START, DATASET_END)
    benchmark, _ = load_market(connection, INDEX, DATASET_START, DATASET_END)
    index_returns = benchmark.set_index("date")["ret_tr_simple"]
    panel = pd.DataFrame({"MKT": index_returns, symbol: stock.set_index("date")["ret_tr_simple"].reindex(index_returns.index)})
    summary, _ = evidence.event_study(panel, events=events, missing_events=missing, windows=spec)
    return {"events": len(events), "windows": windows, "items": [json_record(row) for row in summary.to_dict("records")]}


def _analyze(database_engine, job_input):
    start, end = (date.fromisoformat(job_input[key]) for key in ("from", "to"))
    symbol, include = job_input["instrument_symbol"], job_input["include"]
    try:
        with database_engine.connect() as connection:
            result = market_metrics(connection, symbol, start, end, job_input["risk_free_rate"])
            keys = {key for name in include for key in RISK_GROUPS.get(name, ())}
            result["metrics"] = {key: metric["value"] for key, metric in result["metrics"].items() if key in keys}
            if "anomalies" in include:
                result["anomalies"] = anomaly_summary(connection, symbol, start, end)
                result["assumptions"].append({"id": "A5", "text": "Anomalies use study-wide return/range baselines and a prior-60-day volume window."})
            if "event_study" in include:
                result["event_study"] = event_summary(connection, symbol, start, end, job_input["event_window"])
                result["limitations"].append({"id": "L2", "text": "Seven dated releases were collected. The event estimates are descriptive."})
            return result
    except ApiError as error:
        raise JobFailure(error.code, error.detail) from None


async def analyze_risk(database_engine, job_input):
    return await to_thread(_analyze, database_engine, job_input)


def comparable_return_windows(connection, instrument, horizon, frequency, threshold, *, fund=False):
    """Compare a claim with overlapping calendar windows in the frozen study."""
    if fund:
        rows = connection.execute(text("""
            SELECT nav.nav_date, nav.nav, nav.data_source_id, nav.source_file, source.tier::text
            FROM fund_nav AS nav JOIN data_sources AS source ON nav.data_source_id = source.id
            WHERE nav.fund_id = :instrument AND nav.nav_date BETWEEN :start AND :end ORDER BY nav.nav_date
        """), {"instrument": instrument, "start": DATASET_START, "end": DATASET_END}).all()
        levels = pd.Series([float(row.nav) for row in rows], index=pd.to_datetime([row.nav_date for row in rows]), dtype=float)
        datasets = dict.fromkeys((row.data_source_id, row.source_file, row.tier) for row in rows)
        provenance = [{"data_source_id": source, "file": filename, "tier": tier} for source, filename, tier in datasets]
        basis = "published NAV change"
    else:
        series, provenance = load_market(connection, instrument, DATASET_START, DATASET_END)
        levels = series.set_index("date")["tr_index"] if not series.empty else pd.Series(dtype=float)
        basis = "price index" if instrument == INDEX else "dividend-adjusted total return"

    windows = []
    if not levels.empty:
        offset = pd.DateOffset(**{frequency: horizon})
        for start, begin_level in levels.items():
            end_index = levels.index.searchsorted(start + offset)
            if end_index < len(levels):
                windows.append(float(levels.iloc[end_index] / begin_level - 1))
    context = {"study_start": DATASET_START.isoformat(), "study_end": DATASET_END.isoformat(),
               "windows": len(windows), "basis": basis, "horizon": horizon, "frequency": frequency,
               "end_alignment": "first observation on or after the target date",
               "provenance": provenance,
               "best_return": None, "worst_return": None, "fraction_meeting_claim": None}
    if len(windows) >= 10:
        context.update(best_return=max(windows), worst_return=min(windows),
                       fraction_meeting_claim=sum(result >= threshold for result in windows) / len(windows))
    return context
