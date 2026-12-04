# Research baseline: scripts/risk_return.py, SHA-256 cc80e67981c5226f2c194039fb1392b81475bd4e27a1bc91b81c7ed1716f51cc
"""Risk-Return Engine (Dataset A).

Reads only files under doc/datasetA. Writes CSVs to results/.
Run from the project root:  python scripts/risk_return.py

Outputs
  results/daily_returns.csv      price & total-return (TR) log returns, TR index, per ticker/date
  results/risk_metrics.csv       vol, Sharpe, beta, max drawdown, VaR per stock (+ NIFTY)
  results/fund_checks.csv        NAV returns vs NIFTY 50 (price index)
  results/anomaly_log.csv        every flagged price/volume/range event
  results/data_quality.csv       rows dropped or noted while loading

ASSUMPTIONS (all stated again in feasibility_report.md)
  A1 Risk-free rate: 6.0% p.a. flat, simple, /252 per trading day. NOT observed in the data
     (no T-bill series was collected); it is an assumption. Sharpe at rf=0 is also reported.
  A2 Annualisation factor: 252 trading days.
  A3 Dividends are reinvested at the ex-date close: TR gross return on ex-date
     = (close_t + D) / close_{t-1}. Amounts from the corporate-actions CSV (secondary source).
  A4 ^NSEI is the NIFTY 50 *price* index. No NIFTY 50 Total Return Index is in the data.
  A5 Return anomalies: |z| > 3 using full-sample mean/std of daily TR log returns.
     Volume anomalies: z > 3 vs the mean/std of the PRIOR 60 trading days (current day excluded);
     first 60 days of each series cannot be screened. Range anomalies: z > 3 on (high-low)/prev close,
     full-sample mean/std.
"""
from pathlib import Path
import math
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "doc" / "datasetA"
OUT = ROOT / "results"

RF_ANNUAL = 0.06          # A1 - assumption, not data
TDAYS = 252               # A2
Z = 3.0                   # A5
VOL_WINDOW = 60           # A5
SUSPECT_VOL_X = 50        # volume > 50x prior-60-day median with a normal range => suspected vendor error
STOCKS = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]
INDEX = "^NSEI"
FUNDS = {"120716": "UTI Nifty 50 Index Fund DG", "122639": "Parag Parikh Flexi Cap DG",
         "118955": "HDFC Flexi Cap DG"}
CA_FILE = DATA / "corporate_actions" / "corporate_actions_2025-11-26_to_2026-11-26.csv"


def ohlcv_file(ticker):
    return next((DATA / "ohlcv").glob(f"{ticker}_price_history_*.csv"))


def load_prices(quality):
    """Load all OHLCV files; drop stale zero-volume bars on dates absent from the index."""
    px = {}
    for t in STOCKS + [INDEX]:
        f = ohlcv_file(t)
        d = pd.read_csv(f, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
        d["source_file"] = f.name
        d["source_row"] = d.index + 2          # +1 header, +1 for 1-based line numbers
        px[t] = d
    idx_dates = set(px[INDEX]["date"])
    for t in STOCKS:
        d = px[t]
        bad = d[(d["volume"] <= 0) & (~d["date"].isin(idx_dates))]
        for _, r in bad.iterrows():
            quality.append({"file": r.source_file, "row": r.source_row, "date": r.date.date(),
                            "issue": "zero-volume flat bar (O=H=L=C) on a date with no NIFTY bar; "
                                     "treated as non-trading day and dropped"})
        px[t] = d.drop(bad.index).reset_index(drop=True)
    return px


def load_dividends():
    ca = pd.read_csv(CA_FILE, parse_dates=["ex_date"])
    return ca[ca["action_type"] == "cash dividend"]


def add_returns(d, divs):
    """Price and dividend-adjusted (TR) returns for one ticker (A3)."""
    d = d.copy()
    div = divs.set_index("ex_date")["amount_per_share_inr"]
    d["dividend"] = d["date"].map(div).fillna(0.0)
    prev = d["close"].shift(1)
    d["ret_price_log"] = np.log(d["close"] / prev)
    d["ret_tr_simple"] = (d["close"] + d["dividend"]) / prev - 1
    d["ret_tr_log"] = np.log1p(d["ret_tr_simple"])
    d["tr_index"] = 100 * np.exp(d["ret_tr_log"].fillna(0).cumsum())
    d["range_pct"] = (d["high"] - d["low"]) / prev
    return d


def max_drawdown(level):
    """Largest peak-to-trough fall of a level series; returns (mdd, peak_date, trough_date)."""
    peak = level.cummax()
    dd = level / peak - 1
    trough = dd.idxmin()
    return dd.min(), level.loc[:trough].idxmax(), trough


def risk_metrics(r, mkt, risk_free_rate=RF_ANNUAL):
    """r, mkt: aligned Series of daily simple TR returns (stock) and NIFTY price returns."""
    lr = np.log1p(r)
    constant = r.nunique() == 1
    vol = 0.0 if constant else lr.std(ddof=1) * math.sqrt(TDAYS)
    rf_d = risk_free_rate / TDAYS
    sd = 0.0 if constant else r.std(ddof=1)
    benchmark_variance = 0.0 if mkt.nunique() == 1 else mkt.var(ddof=1)
    sharpe = (r.mean() - rf_d) / sd * math.sqrt(TDAYS) if sd else np.nan
    sharpe0 = r.mean() / sd * math.sqrt(TDAYS) if sd else np.nan
    beta = np.cov(r, mkt, ddof=1)[0, 1] / benchmark_variance if benchmark_variance else np.nan
    var_hist = -np.percentile(r, 5)                               # loss as positive number
    var_param = -(r.mean() - 1.6448536 * sd)
    return vol, sharpe, sharpe0, beta, var_hist, var_param


def fund_statistics(nv, ix):
    """Metrics for NAV and benchmark levels already aligned on common dates."""
    fr, ir = nv.pct_change().dropna(), ix.pct_change().dropna()
    fund_ret = nv.iloc[-1] / nv.iloc[0] - 1
    idx_ret = ix.iloc[-1] / ix.iloc[0] - 1
    benchmark_variance = ir.var(ddof=1) if ir.nunique() > 1 else 0.0
    return {
        "fund_return": fund_ret, "nifty_price_return": idx_ret,
        "fund_minus_nifty_PR": fund_ret - idx_ret,
        "tracking_error_ann_vs_PR": (fr - ir).std(ddof=1) * math.sqrt(TDAYS),
        "beta_vs_nifty": np.cov(fr, ir, ddof=1)[0, 1] / benchmark_variance if benchmark_variance else np.nan,
        "correlation_vs_nifty": fr.corr(ir) if fr.nunique() > 1 and benchmark_variance else np.nan,
        "fund_vol_ann": fr.std(ddof=1) * math.sqrt(TDAYS),
    }


def fund_checks(nifty):
    """NAV period returns vs NIFTY 50 price index over the common date span."""
    rows = []
    n = nifty.set_index("date")["close"]
    for code, name in FUNDS.items():
        f = next((DATA / "nav").glob(f"{code}_mfapi_daily_nav.csv"))
        nav = pd.read_csv(f, parse_dates=["date"]).set_index("date")["nav"]
        common = nav.index.intersection(n.index)              # A: compare only dates with both values
        nv, ix = nav.loc[common], n.loc[common]
        d0, d1 = common.min(), common.max()
        rows.append({
            "scheme_code": code, "scheme": name, "source_file": f.name,
            "start_date": d0.date(), "end_date": d1.date(),
            "nav_start": nv.iloc[0], "nav_end": nv.iloc[-1],
            "nifty_pr_start": ix.iloc[0], "nifty_pr_end": ix.iloc[-1],
            **fund_statistics(nv, ix),
            "n_common_days": len(common),
            "note": "Benchmark is NIFTY 50 PRICE index (^NSEI); NIFTY 50 TRI not in dataset, "
                    "so true tracking difference vs TRI cannot be computed.",
        })
    return pd.DataFrame(rows)


def screen(d, ticker):
    """Flag return, volume and range outliers (A5). Returns list of event dicts."""
    ev = []
    r = d["ret_tr_log"]
    zr = (r - r.mean()) / r.std(ddof=1)
    base = d["volume"].shift(1).rolling(VOL_WINDOW, min_periods=VOL_WINDOW)
    zv = (d["volume"] - base.mean()) / base.std(ddof=1)
    rg = d["range_pct"]
    zg = (rg - rg.mean()) / rg.std(ddof=1)
    tests = [("return_3sigma", zr.abs() > Z, zr, r, "TR log return; full-sample mean/std"),
             ("volume_spike_3sigma_60d", zv > Z, zv, d["volume"], "volume vs prior-60-day mean/std"),
             ("range_outlier_3sigma", zg > Z, zg, rg, "(high-low)/prev close; full-sample mean/std")]
    vol_x = d["volume"] / d["volume"].shift(1).rolling(VOL_WINDOW, min_periods=VOL_WINDOW).median()
    for name, mask, z, val, how in tests:
        for i in d.index[mask.fillna(False)]:
            note = ""
            if name.startswith("volume") and vol_x[i] > SUSPECT_VOL_X and zg[i] < Z:
                note = (f"SUSPECTED VENDOR VOLUME ERROR: {vol_x[i]:.0f}x prior-60d median with no range "
                        "outlier; not verifiable from collected data. Inflates later baselines.")
            ev.append({"data_quality_note": note, "date": d.at[i, "date"].date(), "ticker": ticker, "test": name,
                       "value": val[i], "z_score": z[i], "method": how,
                       "close": d.at[i, "close"], "volume": d.at[i, "volume"],
                       "source_file": d.at[i, "source_file"], "source_row": d.at[i, "source_row"]})
    return ev


def _selfcheck():
    """Smallest checks that break if the TR or drawdown logic breaks."""
    t = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-05"]),
                      "high": 1, "low": 1, "close": [100.0, 98.0, 99.0]})
    divs = pd.DataFrame({"ex_date": pd.to_datetime(["2026-01-02"]), "amount_per_share_inr": [2.0]})
    out = add_returns(t, divs)
    assert abs(out["ret_tr_simple"].iloc[1]) < 1e-12           # 98 + 2 dividend == 100: flat TR
    assert abs(out["tr_index"].iloc[2] - 100 * 99 / 98) < 1e-9
    mdd, pk, tr = max_drawdown(pd.Series([100, 120, 90, 130.0]))
    assert abs(mdd + 0.25) < 1e-12 and pk == 1 and tr == 2


def main():
    _selfcheck()
    OUT.mkdir(exist_ok=True)
    quality = []
    px = load_prices(quality)
    divs = load_dividends()
    nifty = add_returns(px[INDEX], divs.iloc[0:0])     # index: no dividends applied (price index)
    m = nifty.set_index("date")["ret_tr_simple"]       # == price simple return for the index

    all_rows, metrics, events = [], [], []
    for t in STOCKS + [INDEX]:
        d = nifty if t == INDEX else add_returns(px[t], divs[divs["ticker"] == t])
        d.insert(0, "ticker", t)
        all_rows.append(d)
        events += screen(d, t)

        s = d.set_index("date")["ret_tr_simple"].dropna()
        common = s.index.intersection(m.dropna().index)
        vol, sh, sh0, beta, vh, vp = risk_metrics(s.loc[common], m.loc[common])
        lvl = d.set_index("date")["tr_index"]
        mdd, pk, tr = max_drawdown(lvl)
        metrics.append({
            "ticker": t, "series": "NIFTY 50 price index" if t == INDEX else "dividend-adjusted TR",
            "start_date": d["date"].iloc[0].date(), "end_date": d["date"].iloc[-1].date(),
            "n_returns": len(common),
            "first_close": d["close"].iloc[0], "last_close": d["close"].iloc[-1],
            "dividends_inr_total": d["dividend"].sum(),
            "price_return": d["close"].iloc[-1] / d["close"].iloc[0] - 1,
            "total_return": lvl.iloc[-1] / 100 - 1,
            "ann_vol": vol, "sharpe_rf6pct": sh, "sharpe_rf0": sh0, "beta_vs_nifty": beta,
            "max_drawdown": mdd, "mdd_peak_date": pk.date(), "mdd_trough_date": tr.date(),
            "var95_1d_historical": vh, "var95_1d_parametric": vp,
            "source_file": d["source_file"].iloc[0],
        })

    cols = ["ticker", "date", "open", "high", "low", "close", "volume", "dividend", "ret_price_log",
            "ret_tr_simple", "ret_tr_log", "tr_index", "range_pct", "source_file", "source_row"]
    pd.concat(all_rows)[cols].to_csv(OUT / "daily_returns.csv", index=False)
    pd.DataFrame(metrics).to_csv(OUT / "risk_metrics.csv", index=False)
    fund_checks(nifty).to_csv(OUT / "fund_checks.csv", index=False)
    ev = pd.DataFrame(events).sort_values(["date", "ticker", "test"])
    ev.to_csv(OUT / "anomaly_log.csv", index=False)
    for _, r in ev[ev["data_quality_note"] != ""].iterrows():
        quality.append({"file": r.source_file, "row": r.source_row, "date": r.date,
                        "issue": r.data_quality_note + " Kept in data (not altered)."})
    pd.DataFrame(quality).to_csv(OUT / "data_quality.csv", index=False)
    print(pd.DataFrame(metrics).drop(columns="source_file").to_string())
    print(f"\n{len(ev)} anomaly flags written")


if __name__ == "__main__":
    main()
