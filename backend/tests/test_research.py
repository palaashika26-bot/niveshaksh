"""Regression checks against the immutable Phase 4 archive."""

import io
import os
from collections import defaultdict
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app.errors import ApiError
from app.research_core import evidence, risk_return as core
from app.research_seed import ResearchFiles, research_files, seed_research, verified_documents
from app.risk import fund_metrics, market_metrics, market_returns
from app.verification import verify


ARCHIVE = Path(os.environ.get("NIVESHAKSH_DATASET", Path(__file__).resolve().parents[3] / "Niveshaksh_dataset_2026-11-27.zip"))


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    if not ARCHIVE.exists():
        pytest.skip("The local Niveshaksh research archive was not found.")
    with research_files(ARCHIVE) as files:
        for folder in ("ohlcv", "nav", "corporate_actions"):
            target = tmp_path / folder
            target.mkdir()
            for name in files.matching(f"doc/datasetA/{folder}/", ".csv"):
                (target / Path(name).name).write_bytes(files.read(name))
        monkeypatch.setattr(core, "DATA", tmp_path)
        monkeypatch.setattr(core, "CA_FILE", next((tmp_path / "corporate_actions").glob("*.csv")))
        yield files


def archived(files, name):
    return pd.read_csv(io.BytesIO(files.read(f"results/{name}.csv")))


def assert_numbers(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12, equal_nan=True)


def test_market_metrics_returns_and_anomaly_keys(dataset):
    quality = []
    prices, dividends = core.load_prices(quality), core.load_dividends()
    assert len(quality) == 1 and quality[0]["date"].isoformat() == "2026-01-15"
    daily = archived(dataset, "daily_returns")
    expected = archived(dataset, "risk_metrics").set_index("ticker")
    benchmark = core.add_returns(prices[core.INDEX], dividends.iloc[:0]).set_index("date")["ret_tr_simple"].dropna()
    flags = set()
    for symbol, bars in prices.items():
        computed = core.add_returns(bars, dividends[dividends["ticker"] == symbol])
        matched = daily[daily["ticker"] == symbol]
        assert computed["date"].dt.strftime("%Y-%m-%d").tolist() == matched["date"].tolist()
        columns = ["dividend", "ret_price_log", "ret_tr_simple", "ret_tr_log", "tr_index", "range_pct"]
        assert_numbers(computed[columns].to_numpy(), matched[columns].to_numpy())
        daily_returns = computed.set_index("date")["ret_tr_simple"].dropna()
        common = daily_returns.index.intersection(benchmark.index)
        metrics = core.risk_metrics(daily_returns.loc[common], benchmark.loc[common])
        baseline = expected.loc[symbol]
        risk_columns = ["ann_vol", "sharpe_rf6pct", "sharpe_rf0", "beta_vs_nifty", "var95_1d_historical", "var95_1d_parametric"]
        assert_numbers(metrics, baseline[risk_columns].astype(float))
        drawdown, peak, trough = core.max_drawdown(computed.set_index("date")["tr_index"])
        assert_numbers([drawdown, computed["close"].iloc[-1] / computed["close"].iloc[0] - 1,
                        computed["tr_index"].iloc[-1] / 100 - 1],
                       baseline[["max_drawdown", "price_return", "total_return"]].astype(float))
        assert peak.date().isoformat() == baseline["mdd_peak_date"]
        assert trough.date().isoformat() == baseline["mdd_trough_date"]
        assert len(common) == baseline["n_returns"]
        flags.update((item["ticker"], item["date"].isoformat(), item["test"]) for item in core.screen(computed, symbol))
    records = archived(dataset, "anomaly_log")
    assert flags == set(records[["ticker", "date", "test"]].itertuples(index=False, name=None))
    assert len(flags) == 69 and len({day for _, day, _ in flags}) == 38


def test_fund_and_event_outputs(dataset):
    prices = core.load_prices([])
    expected = archived(dataset, "fund_checks")
    fund_results = core.fund_checks(prices[core.INDEX])
    assert [int(code) for code in fund_results["scheme_code"]] == expected["scheme_code"].tolist()
    numeric = expected.select_dtypes(include="number").columns.difference(["scheme_code"])
    assert_numbers(fund_results[numeric].to_numpy(), expected[numeric].to_numpy())

    panel, _ = evidence.load_panel()
    summary, daily = evidence.event_study(panel)
    expected_summary, expected_daily = archived(dataset, "event_study"), archived(dataset, "event_study_daily")
    assert len(summary) == 17 and len(daily) == 77
    for result, saved in ((summary, expected_summary), (daily, expected_daily)):
        numeric = saved.select_dtypes(include="number").columns
        assert_numbers(result[numeric].to_numpy(), saved[numeric].to_numpy())
        identifiers = [key for key in ("ticker", "event", "announcement_date") if key in result]
        assert result[identifiers].fillna("").values.tolist() == saved[identifiers].fillna("").values.tolist()
    icici = summary[(summary["ticker"] == "ICICIBANK.NS") & (summary["announcement_date"] == "2026-07-18")]
    assert {item.isoformat() for item in icici["day0_trading_date"]} == {"2026-07-20"}


def test_constant_returns_and_missing_event_window():
    returns = pd.Series(np.zeros(61))
    vol, sharpe, sharpe_zero, beta, historical, parametric = core.risk_metrics(returns, returns)
    assert [vol, historical, parametric] == [0, 0, 0]
    assert all(np.isnan(value) for value in (sharpe, sharpe_zero, beta))
    nonzero_returns = pd.Series(np.full(61, 0.01))
    assert all(np.isnan(value) for value in core.risk_metrics(nonzero_returns, nonzero_returns)[1:4])

    dates = pd.bdate_range("2026-01-01", periods=7)
    panel = pd.DataFrame({"TCS.NS": 0.002, "MKT": 0.001}, index=dates)
    events = [("TCS.NS", "Early event", "2026-01-02", "synthetic"),
              ("TCS.NS", "After coverage", "2026-02-01", "synthetic")]
    result, _ = evidence.event_study(panel, events=events, missing_events=[], windows=[(0, 1), (-4, 2)])
    early = result[result["event"] == "Early event"]
    assert pd.isna(early.iloc[0]["car_market_model"])
    assert early.iloc[1]["missing_reason"] == "window lacks aligned daily returns"
    assert result.iloc[-1]["missing_reason"] == "no benchmark trading day on or after announcement"


def test_document_manifest_rejects_changed_bytes(dataset):
    manifest = verified_documents(dataset)
    assert len(manifest) == 21
    name = manifest[0]["file"]
    changed = ResearchFiles(dataset.names, lambda path: b"changed" if path.endswith(f"/{name}") else dataset.read(path))
    with pytest.raises(ValueError, match="does not match|do not match"):
        verified_documents(changed)


def test_seed_projection_and_filed_verdicts_without_database(dataset, monkeypatch):
    class Pdf:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def __len__(self):
            return 32

        def __iter__(self):
            return iter(SimpleNamespace(get_text=lambda: "Test page") for _ in range(len(self)))

    # Verify the original document bytes through their manifest and isolate the PDF text reader.
    monkeypatch.setattr("app.research_seed.pymupdf.open", lambda **_: Pdf())
    tables = defaultdict(list)
    sources = dict(enumerate(("company_filing", "amfi_snapshot", "yahoo_ohlcv", "mfapi_nav",
                              "vendor_financials", "yahoo_corporate_actions"), 1))

    def capture_write(statement, parameters=None):
        sql = str(statement).strip()
        if sql.startswith("SELECT code, id FROM data_sources"):
            return SimpleNamespace(all=lambda: [(name, index) for index, name in sources.items()])
        table = sql.split()[2]
        if isinstance(parameters, dict):
            tables[table].append(parameters)
            return SimpleNamespace(scalar_one=lambda: parameters["id"])
        tables[table].extend(parameters)

    seed_counts = seed_research(SimpleNamespace(execute=capture_write), ARCHIVE)
    assert seed_counts == {"instruments": 6, "market_prices": 1488, "corporate_actions": 9, "fund_schemes": 3,
                           "fund_nav": 741, "company_documents": 21, "reconciliation_rows": 39, "anomalies": 69}
    assert len(tables["financial_metrics"]) == 97 and len(tables["analysis_results"]) == 6
    assert sum(row["publication_date"] is None for row in tables["company_documents"]) == 3
    assert sum(row["verified"] for row in tables["corporate_actions"]) == 2
    assert max(row["value"] for row in tables["anomalies"]) == 4_286_728_810
    assert not any(bar["symbol"] == "RELIANCE.NS" and bar["trade_date"] == date(2026, 1, 15) for bar in tables["market_prices"])

    documents = {document["id"]: document for document in tables["company_documents"]}

    def read_metrics(statement, fields):
        rows = []
        for index, row in enumerate(tables["financial_metrics"]):
            if (row["symbol"], row["metric_code"], row["period_start"], row["period_end"]) != (
                fields["symbol"], fields["metric"], fields["start"], fields["end"],
            ):
                continue
            document = documents.get(row.get("document_id"), {})
            joined = {**row, **{key: document.get(key) for key in (
                "title", "doc_type", "reporting_period", "publication_date", "sha256", "source_url",
                "mime_type", "page_count", "extraction_status",
            )}, "id": index, "page_text": None, "tier": "T1" if document else "T3"}
            rows.append(joined)
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))

    cases = [("TCS.NS", "revenue", "Consolidated revenue", 73188.5, "INR_crore", "SUPPORTED"),
             ("INFY.NS", "revenue", "Consolidated filed revenue", 49109.1794, "INR_crore", "CONTRADICTED"),
             ("RELIANCE.NS", "eps_basic", "Consolidated basic EPS", 18.88, "INR_per_share", "INCONCLUSIVE"),
             ("ICICIBANK.NS", "revenue", "Quoted vendor revenue", 88238.17, "INR_crore", "INCONCLUSIVE"),
             ("RELIANCE.NS", "revenue", "Revenue after excise duty", 330601, "INR_crore", "SUPPORTED")]
    for symbol, metric, wording, value, unit, verdict in cases:
        result = verify(SimpleNamespace(execute=read_metrics), {
            "instrument_symbol": symbol, "metric": metric, "basis": "consolidated", "claim_text": wording,
            "claimed_value": value, "claimed_unit": unit, "period": {"start": "2026-07-01", "end": "2026-09-30"},
        })
        assert result["outcome"]["verdict"] == verdict, (symbol, metric, result["outcome"])
        if verdict != "INCONCLUSIVE":
            item = result["evidence"][0]
            assert len(item["sha256"]) == 64 and item["line_item"] and item["location"]

    funds = {row["fund_id"]: row["name"] for row in tables["fund_schemes"]}

    def read_series(statement, fields):
        sql = str(statement)
        if "FROM market_prices" in sql:
            rows = [{**row, "date": row["trade_date"], "tier": "T3"} for row in tables["market_prices"]
                    if row["symbol"] == fields["symbol"] and fields["start"] <= row["trade_date"] <= fields["end"]]
        elif "FROM corporate_actions" in sql:
            rows = [{**row, "tier": "T4"} for row in tables["corporate_actions"]
                    if row["symbol"] == fields["symbol"] and fields["start"] <= row["ex_date"] <= fields["end"]]
        else:
            rows = [{**row, "name": funds[row["fund_id"]]} for row in tables["fund_nav"]
                    if row["fund_id"] == fields["fund_id"] and fields["start"] <= row["nav_date"] <= fields["end"]]
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))

    connection = SimpleNamespace(execute=read_series)
    start, end = date(2025, 11, 26), date(2026, 11, 26)
    history = market_returns(connection, "TCS.NS", start, end)
    assert len(history) == 248 and history[start]["ret_tr_simple"] is None and history[start]["tr_index"] == 100
    with pytest.raises(ApiError, match="at least 60") as insufficient:
        market_metrics(connection, "TCS.NS", start, date(2025, 12, 2), 0.06)
    assert insufficient.value.status_code == 422
    for archived_market in dataset.csv("results/risk_metrics.csv"):
        result = market_metrics(connection, archived_market["ticker"], start, end, 0.06)
        assert result["period"]["n_returns"] == 247
        for field, saved in (("total_return", "total_return"), ("ann_volatility", "ann_vol"), ("sharpe", "sharpe_rf6pct")):
            assert result["metrics"][field]["value"] == pytest.approx(float(archived_market[saved]), rel=0, abs=1e-12)
    for archived_fund in dataset.csv("results/fund_checks.csv"):
        result = fund_metrics(connection, archived_fund["scheme_code"], start, end)
        assert result["period"]["common_days"] == 246
        assert result["metrics"]["tracking_error_ann"]["value"] == pytest.approx(float(archived_fund["tracking_error_ann_vs_PR"]), rel=0, abs=1e-12)
