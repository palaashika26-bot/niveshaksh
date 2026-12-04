# Research baseline: scripts/evidence.py, SHA-256 a169b72f8e70a7395c9bec59e66bc379a38571ce76ac4356e9a388e558d3b644
"""Engine 1 - financial evidence (Dataset B), linked to Dataset A prices.

Run from the project root AFTER risk_return.py:  python scripts/evidence.py

Outputs
  results/event_study.csv        AR/CAR per announcement, windows (0,+1) and (-5,+5)
  results/event_study_daily.csv  daily abnormal returns, day -5..+5, per event
  results/anomaly_crossref.csv   each flagged anomaly classified against disclosures / ex-dates
  results/reconciliation.csv     vendor vs as-filed figures, Q1 and Q2 FY27, kept in separate columns

ASSUMPTIONS (numbered as in feasibility_report.md section 2)
  E1 Event day 0 = the announcement date if it is a trading day, else the next trading day
     (ICICI Bank and HDFC Bank announced on Saturdays). Intraday timing (pre/post market) is not in the
     data, so (0,+1) is used as the primary window to cover after-hours releases.
  E2 Two models: market-adjusted (AR = R_i - R_m) and market model (alpha + beta*R_m) estimated on
     trading days [-120, -11] relative to day 0, minimum 60 observations.
     t-stat = CAR / (sigma_est * sqrt(L)), sigma_est = std of estimation-window (abnormal) returns,
     L = window length. Assumes independent, homoskedastic ARs - indicative only with n=7 events.
  E3 Returns and benchmark contamination: stock = dividend-adjusted simple TR return; market = NIFTY 50 PRICE index return (no TRI
     in the data). Each stock is a NIFTY constituent, so its own reaction is partly inside the
     benchmark; this biases ARs toward zero (more for heavy weights such as HDFC Bank and Reliance).
  E4 Cross-reference window: +/-3 trading days. Precedence when both match:
     disclosure > corporate action. Only same-ticker events count.
"""
from pathlib import Path
import math
import numpy as np
import pandas as pd

from . import risk_return as rr

OUT = rr.ROOT / "results"
VENDOR_DIR = rr.ROOT / "doc" / "datasetB" / "quarterly_financials"
EST = (-120, -11)
MIN_EST = 60
WINDOWS = [(0, 1), (-5, 5)]
XREF_DAYS = 3

# Announcement dates. Source: doc/datasetB/documents/document_manifest.json publication_date
# (Q1/Q2 result documents) and doc/HANDOFF_NOTES.md section 3.
EVENTS = [
    ("TCS.NS", "Q1 FY27 results", "2026-07-09", "manifest: TCS_Q1FY27_press_release_ind_as.pdf"),
    ("ICICIBANK.NS", "Q1 FY27 results", "2026-07-18", "manifest: ICICIBANK_Q1FY27_financial_results.pdf"),
    ("TCS.NS", "Q2 FY27 results", "2026-10-08", "manifest: TCS_Q2FY27_financial_results_ind_as.pdf"),
    ("ICICIBANK.NS", "Q2 FY27 results", "2026-10-17", "manifest: ICICIBANK_Q2FY27_financial_results.pdf"),
    ("HDFCBANK.NS", "Q2 FY27 results", "2026-10-17", "manifest: HDFCBANK_Q2FY27_financial_results.pdf"),
    ("INFY.NS", "Q2 FY27 results", "2026-10-23", "manifest: INFY_Q2FY27_consolidated_audited_results_ind_as.htm"),
    ("RELIANCE.NS", "Q2 FY27 results", "2026-10-30", "manifest: RELIANCE_Q2FY27_media_release.pdf"),
]
# Q1 FY27 dates for these three are NOT in the collected data; reported as gaps, never estimated.
MISSING_EVENTS = [("HDFCBANK.NS", "Q1 FY27 results"), ("INFY.NS", "Q1 FY27 results"),
                  ("RELIANCE.NS", "Q1 FY27 results")]
# Non-result disclosure used only for cross-referencing (source: HANDOFF_NOTES.md section 3).
OTHER_DISCLOSURES = [("INFY.NS", "board-meeting date intimation", "2026-10-19", "HANDOFF_NOTES.md s3")]


def load_panel():
    """Daily TR returns per stock aligned to NIFTY dates (index-aligned trading calendar)."""
    px = rr.load_prices([])
    divs = rr.load_dividends()
    nifty = rr.add_returns(px[rr.INDEX], divs.iloc[0:0]).set_index("date")
    cal = nifty.index                                   # trading calendar = NIFTY dates
    rets = pd.DataFrame({"MKT": nifty["ret_tr_simple"]})
    for t in rr.STOCKS:
        d = rr.add_returns(px[t], divs[divs["ticker"] == t]).set_index("date")
        rets[t] = d["ret_tr_simple"].reindex(cal)
    return rets, divs


def day0_pos(cal, date):
    """E1: position of first trading day on/after date."""
    return int(cal.searchsorted(pd.Timestamp(date)))


def event_study(rets, events=EVENTS, missing_events=MISSING_EVENTS, windows=WINDOWS):
    cal = rets.index
    summary, daily = [], []
    for t, label, date, src in events:
        p0 = day0_pos(cal, date)
        if p0 == len(cal):
            summary.append({"ticker": t, "event": label, "announcement_date": date,
                            "date_source": src, "missing_reason": "no benchmark trading day on or after announcement"})
            continue
        est = rets.iloc[max(0, p0 + EST[0]): max(0, p0 + EST[1] + 1)][[t, "MKT"]].dropna()
        ok = len(est) >= MIN_EST and est["MKT"].nunique() > 1
        beta, alpha = np.polyfit(est["MKT"], est[t], 1) if ok else (np.nan, np.nan)
        sd_ma = (est[t] - est["MKT"]).std(ddof=1)
        sd_mm = (est[t] - alpha - beta * est["MKT"]).std(ddof=2)
        for k in range(min(a for a, _ in windows), max(b for _, b in windows) + 1):
            if not 0 <= p0 + k < len(cal):
                continue
            r, m = rets[t].iloc[p0 + k], rets["MKT"].iloc[p0 + k]
            daily.append({"ticker": t, "event": label, "announcement_date": date,
                          "rel_day": k, "date": cal[p0 + k].date(), "ret_stock_tr": r, "ret_nifty": m,
                          "ar_market_adjusted": r - m, "ar_market_model": r - alpha - beta * m})
        for a, b in windows:
            window = f"({a:+d},{b:+d})"
            w = rets.iloc[max(0, p0 + a): p0 + b + 1][[t, "MKT"]].dropna()
            if len(w) != b - a + 1:
                summary.append({"ticker": t, "event": label, "announcement_date": date,
                                "day0_trading_date": cal[p0].date(), "window": window,
                                "date_source": src, "missing_reason": "window lacks aligned daily returns"})
                continue
            L = len(w)
            car_ma = (w[t] - w["MKT"]).sum()
            car_mm = (w[t] - alpha - beta * w["MKT"]).sum(min_count=L)
            summary.append({
                "ticker": t, "event": label, "announcement_date": date,
                "announcement_weekday": pd.Timestamp(date).day_name(),
                "day0_trading_date": cal[p0].date(), "window": window,
                "window_start": w.index[0].date(), "window_end": w.index[-1].date(), "n_days": L,
                "car_market_adjusted": car_ma, "t_market_adjusted": car_ma / (sd_ma * math.sqrt(L)) if sd_ma > 0 else np.nan,
                "car_market_model": car_mm, "t_market_model": car_mm / (sd_mm * math.sqrt(L)) if sd_mm > 0 else np.nan,
                "mm_alpha": alpha, "mm_beta": beta, "est_window_days": len(est),
                "stock_cum_return": (1 + w[t]).prod() - 1, "nifty_cum_return": (1 + w["MKT"]).prod() - 1,
                "date_source": src,
            })
    for t, label in missing_events:
        summary.append({"ticker": t, "event": label,
                        "date_source": "NOT COMPUTED: announcement date not in collected data"})
    return pd.DataFrame(summary), pd.DataFrame(daily)


def crossref(rets, divs):
    """E4: classify each anomaly by nearby same-ticker disclosures / ex-dates."""
    cal = rets.index
    ev = pd.read_csv(OUT / "anomaly_log.csv", parse_dates=["date"], keep_default_na=False)
    disc = [(t, f"{lab} {d}", pd.Timestamp(d)) for t, lab, d, _ in EVENTS + OTHER_DISCLOSURES]
    exd = [(r.ticker, f"ex-dividend INR {r.amount_per_share_inr:g} {r.ex_date.date()}", r.ex_date)
           for r in divs.itertuples()]
    # NIFTY same-day z-score, to mark market-wide moves (information only; not a class)
    m = np.log1p(rets["MKT"])
    mz = (m - m.mean()) / m.std(ddof=1)
    stock_flags = ev[ev["ticker"] != rr.INDEX].groupby("date")["ticker"].agg(lambda x: set(x))
    rows = []
    for e in ev.itertuples():
        pe = day0_pos(cal, e.date)
        others = sorted(stock_flags.get(e.date, set()) - {e.ticker})   # clustering hint only

        def near(lst):
            return [f"{lab} (rel {day0_pos(cal, d) - pe:+d}td)" for t, lab, d in lst
                    if t == e.ticker and abs(day0_pos(cal, d) - pe) <= XREF_DAYS]
        nd, nc = near(disc), near(exd)
        if e.ticker == rr.INDEX:
            cls = "n/a (index series; no index-level event data collected)"
        elif nd:
            cls = "explained by disclosure"
        elif nc:
            cls = "explained by corporate action"
        else:
            cls = "unexplained"
        rows.append({**{k: getattr(e, k) for k in ("ticker", "test", "value", "z_score",
                                                   "source_file", "source_row", "data_quality_note")},
                     "date": e.date.date(), "classification": cls,
                     "disclosures_within_3td": "; ".join(nd), "ex_dates_within_3td": "; ".join(nc),
                     "nifty_z_same_day": mz.get(e.date, np.nan),
                     "market_wide_move_abs_nifty_z_gt2": bool(abs(mz.get(e.date, 0)) > 2),
                     "other_stocks_flagged_same_day": " ".join(others)})
    cols = ["date", "ticker", "test", "value", "z_score", "classification", "disclosures_within_3td",
            "ex_dates_within_3td", "nifty_z_same_day", "market_wide_move_abs_nifty_z_gt2",
            "other_stocks_flagged_same_day", "data_quality_note", "source_file", "source_row"]
    return pd.DataFrame(rows)[cols]


# ---------------------------------------------------------------------------------------------
# As-filed figures, transcribed by hand from the original documents (INR crore; EPS in INR).
# Each tuple: (ticker, quarter, metric, value, line item / basis, document, location)
# Q1 FY27 values come from the comparative "quarter ended June 30, 2026" column of the Q2 filing
# unless a Q1 document exists in the collection (TCS press release, ICICI Q1 results).
D = "doc/datasetB/documents/"
FILED = [
    # TCS - consolidated Ind AS, audited
    ("TCS.NS", "Q2 FY27", "revenue", 73188, "Revenue from operations (consolidated)", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q2 FY27", "net_income", 13884, "Profit attributable to shareholders of the Company", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q2 FY27", "eps_basic", 38.37, "EPS basic and diluted", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q1 FY27", "revenue", 72275, "Revenue from operations (Q2 filing, June-26 column)", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q1 FY27", "revenue", 72275, "Revenue (Q1 press release)", D + "TCS_Q1FY27_press_release_ind_as.pdf", "p.11"),
    ("TCS.NS", "Q1 FY27", "net_income", 13349, "Profit attributable to shareholders, as reported incl. exceptional items (Q2 filing, June-26 column)", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q1 FY27", "net_income", 13849, "REFERENCE: Net profit EXCLUDING exceptional items (Q1 press release headline)", D + "TCS_Q1FY27_press_release_ind_as.pdf", "p.2, p.11"),
    ("TCS.NS", "Q1 FY27", "eps_basic", 36.90, "EPS basic and diluted, as reported (Q2 filing, June-26 column)", D + "TCS_Q2FY27_financial_results_ind_as.pdf", "p.8"),
    ("TCS.NS", "Q1 FY27", "eps_basic", 38.28, "REFERENCE: EPS excluding exceptional items (Q1 press release)", D + "TCS_Q1FY27_press_release_ind_as.pdf", "p.11"),
    # Infosys - consolidated Ind AS, audited (HTML, no page numbers)
    ("INFY.NS", "Q2 FY27", "revenue", 49244, "Revenue from operations", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Sep-30-2026 column"),
    ("INFY.NS", "Q2 FY27", "net_income", 7823, "Profit attributable to owners of the company", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Sep-30-2026 column"),
    ("INFY.NS", "Q2 FY27", "net_income", 7838, "REFERENCE: Profit for the period (incl. NCI 15)", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Sep-30-2026 column"),
    ("INFY.NS", "Q2 FY27", "eps_basic", 19.32, "Basic EPS", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Sep-30-2026 column"),
    ("INFY.NS", "Q1 FY27", "revenue", 48211, "Revenue from operations", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Jun-30-2026 column"),
    ("INFY.NS", "Q1 FY27", "net_income", 7769, "Profit attributable to owners of the company", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Jun-30-2026 column"),
    ("INFY.NS", "Q1 FY27", "eps_basic", 19.19, "Basic EPS", D + "INFY_Q2FY27_consolidated_audited_results_ind_as.htm", "main results table, Jun-30-2026 column"),
    # HDFC Bank - consolidated, unaudited (scanned PDF; OCR text layer misreads digits, values
    # checked by arithmetic: total income = interest earned + other income; PAT = PAT before MI - MI)
    ("HDFCBANK.NS", "Q2 FY27", "revenue", 129358.69, "Total income (interest earned + other income), consolidated", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    ("HDFCBANK.NS", "Q2 FY27", "net_income", 20700.03, "Net profit for the period after minority interest, consolidated", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    ("HDFCBANK.NS", "Q2 FY27", "net_income", 19509.96, "REFERENCE: standalone net profit (press release headline 195.1 bn)", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.1 (verified on rendered page image)"),
    ("HDFCBANK.NS", "Q2 FY27", "eps_basic", 13.43, "Basic EPS, consolidated", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    ("HDFCBANK.NS", "Q1 FY27", "revenue", 133110.36, "Total income, consolidated (June-26 column)", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    ("HDFCBANK.NS", "Q1 FY27", "net_income", 19244.71, "Net profit after minority interest, consolidated (June-26 column)", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    ("HDFCBANK.NS", "Q1 FY27", "eps_basic", 12.50, "Basic EPS, consolidated (June-26 column)", D + "HDFCBANK_Q2FY27_financial_results.pdf", "p.8"),
    # ICICI Bank - consolidated
    ("ICICIBANK.NS", "Q2 FY27", "revenue", 88161.18, "Total income, consolidated (nearest filed line; vendor revenue definition unknown)", D + "ICICIBANK_Q2FY27_financial_results.pdf", "p.11"),
    ("ICICIBANK.NS", "Q2 FY27", "net_income", 16333.18, "Net profit for the period, consolidated", D + "ICICIBANK_Q2FY27_financial_results.pdf", "p.11"),
    ("ICICIBANK.NS", "Q2 FY27", "net_income", 14843, "REFERENCE: standalone profit after tax", D + "ICICIBANK_Q2FY27_performance_review.pdf", "p.1"),
    ("ICICIBANK.NS", "Q2 FY27", "eps_basic", 22.76, "Basic EPS, consolidated", D + "ICICIBANK_Q2FY27_financial_results.pdf", "p.11"),
    ("ICICIBANK.NS", "Q1 FY27", "revenue", 79689.22, "Total income, consolidated (nearest filed line; vendor revenue definition unknown)", D + "ICICIBANK_Q1FY27_financial_results.pdf", "p.9"),
    ("ICICIBANK.NS", "Q1 FY27", "net_income", 15440.06, "Net profit for the period, consolidated", D + "ICICIBANK_Q1FY27_financial_results.pdf", "p.9"),
    ("ICICIBANK.NS", "Q1 FY27", "eps_basic", 21.54, "Basic EPS, consolidated", D + "ICICIBANK_Q1FY27_financial_results.pdf", "p.9"),
    # Reliance - consolidated, media release table "Consolidated financial results" (audited FY column only)
    ("RELIANCE.NS", "Q2 FY27", "revenue", 332861, "Revenue from operations (after GST)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q2 FY27", "revenue", 330601, "DERIVED: revenue from operations 332,861 less excise duty 2,260 (both filed lines)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q2 FY27", "net_income", 25548, "Net profit attributable to owners of the Company", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q2 FY27", "net_income", 29550, "REFERENCE: PAT and share of associates & JVs (incl. NCI 4,002)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q2 FY27", "eps_basic", None, "EPS not stated in any collected Reliance document", D + "RELIANCE_Q2FY27_media_release.pdf", "-"),
    ("RELIANCE.NS", "Q1 FY27", "revenue", 311850, "Revenue from operations (June-26 column)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q1 FY27", "revenue", 309468, "DERIVED: revenue from operations 311,850 less excise duty 2,382 (both filed lines)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q1 FY27", "net_income", 20946, "Net profit attributable to owners of the Company (June-26 column)", D + "RELIANCE_Q2FY27_media_release.pdf", "p.23"),
    ("RELIANCE.NS", "Q1 FY27", "eps_basic", None, "EPS not stated in any collected Reliance document", D + "RELIANCE_Q2FY27_media_release.pdf", "-"),
]
VENDOR_COL = {"revenue": "revenue", "net_income": "netIncome", "eps_basic": "eps"}
PERIOD = {"Q2 FY27": "2027 Q2", "Q1 FY27": "2027 Q1"}


def reconciliation():
    rows = []
    for t, q, metric, filed, item, doc, loc in FILED:
        f = next(VENDOR_DIR.glob(f"{t}_income_statement_*.csv"))
        v = pd.read_csv(f)
        i = v.index[v["period"] == PERIOD[q]][0]
        raw = v.at[i, VENDOR_COL[metric]]
        vend = raw if metric == "eps_basic" else raw / 1e7          # rupees -> crore
        if filed is None:
            status, diff, pct = "NOT VERIFIABLE (no filed value in collection)", None, None
        else:
            diff = vend - filed
            pct = diff / filed
            tol = 0.005 if metric == "eps_basic" else 0.5           # rounding tolerance
            kind = "REFERENCE" if item.startswith("REFERENCE") else (
                "DERIVED" if item.startswith("DERIVED") else "PRIMARY")
            status = ("MATCH" if abs(diff) <= tol else ("DIFFERENT BASIS" if kind == "REFERENCE" else "DIFFERS")) + f" ({kind})"
        rows.append({"ticker": t, "quarter": q, "metric": metric,
                     "vendor_value": round(vend, 4), "vendor_source_file": f.name,
                     "vendor_row": i + 2, "vendor_column": VENDOR_COL[metric],
                     "filed_value": filed, "filed_line_item": item, "filed_document": doc,
                     "filed_location": loc, "vendor_minus_filed": diff,
                     "vendor_minus_filed_pct": pct, "status": status,
                     "units": "INR" if metric == "eps_basic" else "INR crore"})
    return pd.DataFrame(rows)


def main():
    rets, divs = load_panel()
    es, daily = event_study(rets)
    es.to_csv(OUT / "event_study.csv", index=False)
    daily.to_csv(OUT / "event_study_daily.csv", index=False)
    xr = crossref(rets, divs)
    xr.to_csv(OUT / "anomaly_crossref.csv", index=False)
    rec = reconciliation()
    rec.to_csv(OUT / "reconciliation.csv", index=False)
    pd.set_option("display.width", 250)
    print(es[["ticker", "event", "day0_trading_date", "window", "car_market_adjusted",
              "t_market_adjusted", "car_market_model", "t_market_model", "est_window_days"]].to_string())
    print(xr.groupby(["classification"]).size())
    print(rec[["ticker", "quarter", "metric", "vendor_value", "filed_value", "vendor_minus_filed_pct",
               "status"]].to_string())


if __name__ == "__main__":
    main()
