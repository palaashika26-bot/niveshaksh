# 00 — Research & Dataset Audit

**Project:** Niveshaksh — AI-powered financial verification and risk intelligence for Indian retail investors
**Audit date:** 29 November 2026
**Auditor:** development agent (Phase 1, Task 1)
**Status:** complete — dataset accepted as the project's evidence base

---

## 1. Purpose and method

This audit establishes, before any application code is written:

1. what research assets actually exist on disk;
2. whether the nine documented result files are genuine, reproducible outputs;
3. whether the 21 company documents still match their recorded SHA-256 hashes;
4. which documented claims are accurate and which are not;
5. which data gaps constrain the four engines.

Method: read every research document, read both scripts end to end, then **re-run both scripts on a throwaway copy of the dataset** and compare SHA-256 hashes of all nine outputs against the originals. The originals were never modified during this audit.

---

## 2. Asset inventory (verified on disk)

Root: `niveshaksh/Niveshaksh_dataset_2026-11-27/Niveshaksh_dataset/`

### 2.1 Documents

| File | Size | Role |
|---|---|---|
| `feasibility_report.md` | 23.8 KB | Primary research findings: methods, assumptions A1–A6/E1–E4, results narrative, limitations, recommendations |
| `niveshaksh/00_overview.md` | 10.1 KB | Engine architecture, file→engine mapping, source tiers T1–T5, educational boundary |
| `doc/HANDOFF_NOTES.md` | 6.0 KB | Data-collection log, verification performed, known gaps |
| `doc/dataset_collection_README.md` | 3.2 KB | Collection summary and provenance |
| `doc/CLAUDE_PROMPT.md` | 5.4 KB | Task brief used to produce the analysis |
| `doc/indian_market_data_collection.xlsx` | 18.6 KB | 9-sheet summary workbook (not yet machine-verified) |

**Discrepancy D1.** The master instruction names a document *"Niveshaksh Research Explained: Indian Stock Data, Findings and Plan"*. **No file with that title exists.** Its content is distributed across `feasibility_report.md`, `niveshaksh/00_overview.md` and `doc/HANDOFF_NOTES.md`. Treat those three as the authoritative research record. No substitute document will be invented.

### 2.2 Dataset A — market data

| Asset | Verified content |
|---|---|
| OHLCV — 5 stocks + `^NSEI` | 248 rows each, except RELIANCE **249** rows (the extra bar is the known bad 2026-01-15 zero-volume bar that `risk_return.py` drops). Columns `date, open, high, low, close, volume`. Zero nulls. Range 2025-11-26 → 2026-11-26. |
| NAV — 3 schemes | 247 rows each, 2025-11-26 → 2026-11-26, zero nulls. 120716 (UTI Nifty 50 Index DG), 122639 (Parag Parikh Flexi Cap DG), 118955 (HDFC Flexi Cap DG). |
| `AMFI_NAVAll_2026-11-26.txt` | 18,311 lines — matches the documented count exactly. |
| Corporate actions | 9 cash dividends, 0 splits/bonus. Secondary source (Yahoo Finance), correctly labelled as such in every row. |

### 2.3 Dataset B — financial evidence

| Asset | Verified content |
|---|---|
| `documents/` | **21 files** (20 PDF + 1 HTM) + `document_manifest.json` |
| Manifest integrity | **21 of 21 SHA-256 hashes match the files on disk; 0 mismatches, 0 missing.** Manifest fields: `company, doc_type, file, http_status, period, publication_date, retrieved_utc, sha256, size_bytes, source_url` |
| `quarterly_financials/` | 5 CSVs × 4 quarters (`2027 Q2, 2027 Q1, 2026 Q4, 2026 Q3`), vendor-standardised, raw rupees; ÷1e7 for crore |

The 21 documents: HDFCBANK 4, ICICIBANK 5, INFY 4, RELIANCE 4, TCS 4.

### 2.4 Results — all nine documented outputs exist

| File | Data rows | Documented rows | Match |
|---|---|---|---|
| `daily_returns.csv` | 1,488 | 1,488 | yes |
| `risk_metrics.csv` | 6 | 6 | yes |
| `fund_checks.csv` | 3 | 3 | yes |
| `anomaly_log.csv` | 69 | 69 | yes |
| `anomaly_crossref.csv` | 69 | 69 | yes |
| `event_study.csv` | 17 | 17 | yes |
| `event_study_daily.csv` | 77 | 77 | yes |
| `reconciliation.csv` | 39 | 39 | yes |
| `data_quality.csv` | 2 | 2 | yes |

**Every row in every result file carries provenance columns** (`source_file`, `source_row` and/or document + page/location). This satisfies the instruction to preserve data provenance and is a structural advantage the backend must keep.

---

## 3. Reproducibility test (executed, not assumed)

Environment used for the test: isolated venv, **Python 3.12.9**, pandas 3.1.1, numpy 2.5.5, scipy 1.18.1, Windows. A full copy of the dataset was made to a temp directory; `scripts/risk_return.py` then `scripts/evidence.py` were run there.

```
risk_return.py  -> _selfcheck() passed
                   6 metric rows printed
                   69 anomaly flags written
evidence.py     -> event study, crossref, reconciliation written
```

Hash comparison, original vs regenerated:

| Output | Result |
|---|---|
| all 9 CSVs | **IDENTICAL (byte-for-byte)** |

`risk_metrics.csv` numbers reproduce the feasibility report exactly (e.g. RELIANCE total return −10.65%, vol 24.58%, beta 0.989, MDD −26.94%; ICICIBANK +18.13%, Sharpe 0.612). The scripts are deterministic and the documented figures are honest.

**Implications**
- Both scripts are safe to reuse as the calculation core. Do not reimplement them.
- The audit also confirms the toolchain: `python` alias is broken on this machine; use `py` or a venv interpreter.
- `scipy` is installed but **currently unused** by either script (VaR is percentile-based). Engine 3 may not need it.

---

## 4. Provenance register (must be surfaced in the UI)

| Tier | Source | Project assets | Confidence rule |
|---|---|---|---|
| T1 Primary filing | Company audited/reviewed results | 21 documents | Ground truth for numbers |
| T2 Exchange / official body | NSE, BSE, AMFI | AMFI NAVAll snapshot only | Preferred where available |
| T3 Vendor | Commercial/reprocessed | OHLCV, mfapi NAV, quarterly financials | Check against T1 before use |
| T4 Secondary | Third-party republication | Yahoo corporate actions | Flag as unverified |
| T5 Unverified claim | Investor-facing claim text | **none collected** | Never presented as fact |

Verified vendor-vs-filing outcome (`results/reconciliation.csv`, 39 rows, reproduced on re-run):

| Status | Rows | Where |
|---|---|---|
| `MATCH (PRIMARY)` | 22 | TCS, HDFC Bank (all), Infosys Q1, ICICI net income/EPS, Reliance net income |
| `DIFFERS (PRIMARY)` | 7 | Infosys Q2 revenue/net income/EPS; ICICI Q1 + Q2 revenue; Reliance Q1 + Q2 revenue (pre-excise) |
| `MATCH (DERIVED)` | 2 | Reliance revenue after deducting filed excise duty |
| `DIFFERENT BASIS (REFERENCE)` | 6 | Standalone vs consolidated, PAT incl./excl. exceptional items, PAT incl. NCI |
| `NOT VERIFIABLE` | 2 | Reliance EPS (not stated in any collected document) |

The research report's summary sentence ("of 20 net-income and EPS checks, 16 match, 2 differ, 2 cannot be verified") is consistent with these rows.

- **Rule for Engine 1:** filed values always win. Infosys Q2 FY27 = revenue ₹49,244 cr, profit ₹7,838 cr (₹7,823 cr to owners), EPS ₹19.32. Never use vendor bank "revenue".

---

## 5. Limitations register (inherited by every engine)

| ID | Limitation | Consequence |
|---|---|---|
| L1 | One year of data, 5 stocks | No regime separation, no out-of-sample validation, Sharpe SE ≈ 1.0 so no Sharpe is statistically distinguishable from zero |
| L2 | 7 usable events; 3 Q1 FY27 dates missing (HDFCBANK, INFY, RELIANCE) | No pooled event-study claims; 3 rows in `event_study.csv` are explicitly "NOT COMPUTED" |
| L3 | Only Q1/Q2 FY27 result dates collected; no other announcements | 46 of 60 stock anomaly flags are "unexplained" — this means *no event data*, not *no cause* |
| L4 | Benchmark is NIFTY 50 **price** index, no TRI | Tracking difference vs TRI unknown; beta/AR use price index; every stock is inside the benchmark (contamination) |
| L5 | Prices are unadjusted closes; dividends from a secondary source | 2 of 9 ex-dates verified against filings, 7 unverified; handled by TR adjustment but assumption-dependent |
| L6 | No official NSE/BSE bhavcopy | Prices and volumes unverified; ICICIBANK 2026-11-18 volume (z≈563) is a suspected vendor error, kept and flagged |
| L7 | Risk-free rate 6.0% is an assumption | No T-bill series collected; Sharpe at rf=0 reported alongside |
| L8 | Vendor fundamentals standardised, not as-filed | Revenue not comparable across companies; banks differ; Reliance net of excise |
| L9 | HDFC Bank results PDF is a scan with a corrupted text layer | Any OCR path in the app must handle this; figures were verified manually and are hard-coded in `evidence.py` `FILED` |
| L10 | No claim corpus, no regulatory reference texts | **Engine 2 has no demonstration input** (see §6) |
| L11 | The study window is a fixed historical year, 2025-11-26 → 2026-11-26, ending three days before project start | All UI copy must state the window explicitly and must never imply live market data |

---

## 6. Gaps that block engines (critical path)

| Gap | Blocks | Severity |
|---|---|---|
| **No claim / influencer corpus** (T5 empty) | Engine 2's core demo | **High** — must be solved before 16 Dec |
| No regulatory reference texts (SEBI registration claims, disclaimer wording) | Engine 2 registration checks; Engine 4 disclaimer wording | Medium |
| Incomplete announcement calendar | Trustworthy anomaly attribution | Medium — can be reported as a limitation instead |
| No NIFTY 50 TRI, no sector indices | True tracking difference, sector-adjusted AR | Low for MVP |
| Reliance EPS absent from collected documents | One reconciliation cell stays "not verifiable" | Low — correct behaviour, keep it |
| No release timestamps (pre/post market) | Event-day precision | Low — (0,+1) window mitigates |

**Decision required from the user before Phase 5:** Engine 2 cannot be demonstrated on real data unless we collect a small, citable corpus of publicly posted financial claims (with URL, date, screenshot/PDF, and preserved text). Fabricating posts is forbidden by the master instruction. Options: (a) collect 10–20 real public posts manually, (b) restrict Engine 2's demo to user-pasted text with the claim corpus absent and label coverage as a known limitation, (c) both.

---

## 7. Consequences for the fixed schedule

- Phase 4 (Engine 1 + Engine 3) is **low risk**: the calculation core is proven and reproducible. Work is predominantly API wrapping, schema design and explanation text.
- Phase 5 (Engine 2 + Engine 4) carries the **only serious data risk** (§6). Resolve the corpus question during Phase 2–3, not in Phase 5.
- `evidence.py` hard-codes the `FILED` table and 7 event dates. These must move into PostgreSQL with the same values and citations — not be recomputed by the LLM.
- No model retraining, no ML anomaly detector: the research explicitly rules this out at this sample size.

---

## 8. Verdict

**Dataset accepted.** It is internally consistent, hash-verified, and byte-reproducible. Every documented figure I spot-checked is produced by the scripts. The documented caveats are accurate and unusually honest.

It is sufficient for a **functional MVP** of Engines 1, 3 and 4, and for Engine 2's *analysis* capability — but not for Engine 2's *demonstration* until a claim corpus exists (§6).

No files inside `Niveshaksh_dataset_2026-11-27/` were modified by this audit. That directory is treated as **read-only input** from here on.
