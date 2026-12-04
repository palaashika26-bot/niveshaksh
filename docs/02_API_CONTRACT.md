# 02 — API Contract (v1)

**Project:** Niveshaksh
**Base URL (dev):** `http://localhost:8000`
**Base URL (prod):** `https://<render-service>.onrender.com`
**Version:** v1, prefix `/api/v1`
**Date:** 29 November 2026
**Status:** design baseline for Phase 3

> **About the examples.** Every number below is an **illustrative placeholder** chosen to
> show the response shape. None of it is market data. The real values come from
> PostgreSQL, seeded from the verified research outputs, and each response carries
> provenance so a reader can tell the difference.

---

## 1. Conventions

### 1.1 Format

- JSON (`application/json; charset=utf-8`) except uploads (`multipart/form-data`).
- All timestamps are ISO-8601 UTC with `Z`.
- Dates are `YYYY-MM-DD`. Monetary values are **numbers**, never pre-formatted strings.
  The frontend formats; the API never returns "₹1,384 crore" as a value.
- Units are explicit fields: `INR_crore`, `INR_per_share`, `ratio`, `percent`, `index_points`.

### 1.2 Success envelope

```json
{
  "data": {},
  "meta": {
    "request_id": "req_01J8Z3K9YQ",
    "generated_at": "2026-11-29T10:15:00Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice."
    ]
  }
}
```

`meta.disclaimers` is always present on analytical responses. `meta.methodology_version`
identifies the calculation rules (see `04_ENGINE_DESIGN.md` §1.6).

### 1.3 Error envelope

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid fields.",
    "details": [
      { "field": "claimed_value", "issue": "must be a number" }
    ],
    "request_id": "req_01J8Z3K9YQ"
  }
}
```

### 1.4 Error codes

| HTTP | `code` | Meaning | Client action |
|---|---|---|---|
| 400 | `VALIDATION_ERROR` | Schema or value failed validation | Fix fields; show `details` |
| 400 | `INVALID_DATE_RANGE` | `from` after `to`, or outside dataset window | Correct range |
| 401 | `SESSION_REQUIRED` | No `client_session` cookie on a write endpoint | Re-bootstrap session |
| 403 | `NOT_OWNER` | Analysis/report belongs to another session | Do not retry |
| 404 | `NOT_FOUND` | Unknown symbol, fund, analysis or report | Stop polling |
| 405 | `METHOD_NOT_ALLOWED` | Wrong verb | Programming error |
| 413 | `FILE_TOO_LARGE` | Upload exceeds `MAX_UPLOAD_MB` | Choose a smaller file |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Not PDF/PNG/JPEG after magic-byte check | Convert the file |
| 422 | `NO_FINANCIAL_CLAIM_FOUND` | Text yielded no analysable claim | Reword or supply more text |
| 422 | `UNSUPPORTED_METRIC` | Metric not in the verified set | Use the listed metrics |
| 429 | `RATE_LIMITED` | Window exceeded | Back off using `Retry-After` |
| 500 | `INTERNAL_ERROR` | Unexpected server fault | Retry once, then report `request_id` |
| 502 | `UPSTREAM_AI_FAILURE` | LLM/OCR provider failed or timed out | Analysis marked `failed`; retry allowed |
| 503 | `DATA_UNAVAILABLE` | Required series/document missing for this request | Show as an explicit limitation |
| 504 | `ANALYSIS_TIMEOUT` | Job exceeded 120 s | Retry |

### 1.5 Status model (analyses and reports)

```text
queued ──► running ──► succeeded
   │          │
   └──────────┴──────► failed  (error_code + user_message populated)
```

Polling guidance: start at 1 s, back off to 3 s, stop after 120 s and surface a retry.
`GET` on an analysis older than 10 minutes still `running` returns `failed` with
`ANALYSIS_TIMEOUT` (crash recovery, architecture §F).

### 1.6 Identifiers

| Identifier | Format | Stability |
|---|---|---|
| `symbol` | NSE ticker with exchange suffix, e.g. `RELIANCE.NS`, `^NSEI` | Stable |
| `fund_id` | AMFI scheme code, e.g. `120716` | Stable |
| `document_id` | UUIDv4 | Stable per document |
| `analysis_id` | UUIDv4 | Per request, immutable |
| `report_id` | UUIDv4 | Per report, immutable |
| `request_id` | `req_` + ULID | Per HTTP request, for logs |

### 1.7 Common query parameters

| Name | Type | Default | Notes |
|---|---|---|---|
| `from` | date | dataset start (2025-11-26) | Inclusive |
| `to` | date | dataset end (2026-11-26) | Inclusive |
| `limit` | int 1–500 | 100 | Pagination for list endpoints |
| `offset` | int ≥ 0 | 0 | Pagination |

Errors: `INVALID_DATE_RANGE` when `from > to` or either date lies outside the dataset
window (the API serves a frozen historical window and never extrapolates).

---

## A. Health and system

### A.1 `GET /health`

| | |
|---|---|
| **Purpose** | Liveness probe for Render; must not touch the DB or the LLM |
| **Engine** | none (infrastructure) |
| **Auth** | none |
| **Parameters** | none |

**Response `200`**
```json
{ "status": "ok", "service": "niveshaksh-api", "version": "1.0.0" }
```

**Validation:** none.
**Errors:** `500` only if the process is broken (Render then restarts it).

### A.2 `GET /api/v1/system/status`

| | |
|---|---|
| **Purpose** | Dataset coverage, row counts, engine readiness, and which capabilities are degraded |
| **Engine** | none (reads metadata) |
| **Auth** | none |

**Response `200`**
```json
{
  "data": {
    "dataset": {
      "window_start": "2025-11-26",
      "window_end": "2026-11-26",
      "instruments": 6,
      "funds": 3,
      "documents": 21,
      "anomaly_flags": 69,
      "reconciliation_rows": 39,
      "methodology_version": "niv-1.0.0"
    },
    "engines": [
      { "id": "E1", "state": "ready", "note": "Filed values loaded for Q1/Q2 FY27" },
      { "id": "E2", "state": "degraded", "note": "No curated claim corpus; user input only" },
      { "id": "E3", "state": "ready", "note": "Benchmark is NIFTY 50 price index; no TRI" },
      { "id": "E4", "state": "ready", "note": "LLM composer with numeric guard" }
    ],
    "known_limitations": ["L1", "L3", "L4", "L5", "L10"]
  },
  "meta": { "request_id": "req_01J8Z3K9YQ", "generated_at": "2026-11-29T10:15:00Z", "methodology_version": "niv-1.0.0", "disclaimers": [] }
}
```

**Validation:** none.
**Errors:** `503 DATA_UNAVAILABLE` if the seed has not run (checked by a metadata query).

---

## B. Market data

### B.1 `GET /api/v1/instruments`

| | |
|---|---|
| **Purpose** | List the covered instruments (5 stocks + NIFTY 50) with coverage metadata |
| **Engine** | E3 (read model) |
| **Auth** | none |

**Query:** `type` (optional: `stock` \| `index`), `q` (optional search on symbol/name), `limit`, `offset`.

**Response `200`**
```json
{
  "data": {
    "items": [
      {
        "symbol": "TCS.NS",
        "name": "Tata Consultancy Services",
        "instrument_type": "stock",
        "currency": "INR",
        "coverage_start": "2025-11-26",
        "coverage_end": "2026-11-26",
        "bars": 248,
        "dividends_in_window": 4,
        "sources": ["yahoo_vendor_ohlcv", "yahoo_corporate_actions"]
      }
    ],
    "count": 1
  },
  "meta": { "request_id": "req_…", "generated_at": "…", "methodology_version": "niv-1.0.0", "disclaimers": ["…"] }
}
```

**Validation:** `limit` 1–500; unknown `type` → `VALIDATION_ERROR`.
**Errors:** `400`, `500`.

### B.2 `GET /api/v1/instruments/{symbol}`

| | |
|---|---|
| **Purpose** | One instrument with its provenance, corporate actions and documented data-quality issues |
| **Engine** | E3 (read model) |
| **Auth** | none |

**Parameters:** `symbol` (path, e.g. `INFY.NS`).

**Response `200`**
```json
{
  "data": {
    "symbol": "INFY.NS",
    "name": "Infosys Limited",
    "instrument_type": "stock",
    "currency": "INR",
    "benchmark_symbol": "^NSEI",
    "coverage": { "start": "2025-11-26", "end": "2026-11-26", "bars": 248 },
    "price_basis": "close, unadjusted; total-return computed with dividends",
    "corporate_actions": [
      { "type": "cash_dividend", "amount_per_share": 25.0, "ex_date": "2026-06-10", "source_tier": "T4" }
    ],
    "data_quality_issues": [],
    "source": { "data_source_id": 4, "name": "Yahoo Finance OHLCV (vendor)", "tier": "T3", "retrieved_at": "2026-11-27T06:31:00Z" }
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** `symbol` must exist in `instruments` (case-sensitive canonical form).
**Errors:** `404 NOT_FOUND`, `500`.

### B.3 `GET /api/v1/market/{symbol}/history`

| | |
|---|---|
| **Purpose** | OHLCV plus computed simple/log/TR returns and TR index for charting |
| **Engine** | E3 (deterministic; uses `risk_return.add_returns`) |
| **Auth** | none |

**Query:** `from`, `to`, `fields` (optional CSV: `ohlcv,returns,tr_index,range`), `limit`, `offset`.

**Response `200`**
```json
{
  "data": {
    "symbol": "TCS.NS",
    "currency": "INR",
    "adjustment": { "dividends_applied": true, "splits_in_window": 0, "basis": "simple total return on ex-date" },
    "series": [
      {
        "date": "2026-10-14",
        "open": 3200.0,
        "high": 3240.5,
        "low": 3160.2,
        "close": 3205.4,
        "volume": 2100000,
        "dividend": 12.0,
        "ret_tr_simple": 0.0034,
        "ret_tr_log": 0.0034,
        "tr_index": 97.12,
        "range_pct": 0.0251
      }
    ],
    "count": 1,
    "source_file": "TCS.NS_price_history_2025-11-26_2026-11-26_1day_cd0858.csv"
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** valid symbol; `from` ≤ `to`; both inside window; `fields` tokens from the allow-list.
**Errors:** `400 INVALID_DATE_RANGE`, `404 NOT_FOUND`, `500`.
**Note:** values in this example are placeholders, not the research series.

### B.4 `GET /api/v1/market/{symbol}/metrics`

| | |
|---|---|
| **Purpose** | Period risk/return metrics with formulas, assumptions and limitations |
| **Engine** | E3 |
| **Auth** | none |

**Query:** `from`, `to`, `risk_free_rate` (optional, default `0.06`, range 0–0.20).

**Response `200`**
```json
{
  "data": {
    "symbol": "TCS.NS",
    "period": { "start": "2025-11-26", "end": "2026-11-26", "n_returns": 247, "trading_days_per_year": 252 },
    "metrics": {
      "price_return": { "value": -0.1652, "unit": "ratio" },
      "total_return": { "value": -0.1298, "unit": "ratio", "note": "dividend-adjusted" },
      "ann_volatility": { "value": 0.3089, "unit": "ratio" },
      "sharpe": { "value": -0.5002, "unit": "ratio", "risk_free_rate": 0.06 },
      "sharpe_rf0": { "value": -0.3057, "unit": "ratio" },
      "beta": { "value": 0.714, "unit": "ratio", "benchmark": "^NSEI" },
      "max_drawdown": { "value": -0.385, "unit": "ratio", "peak_date": "2025-12-22", "trough_date": "2026-07-01" },
      "var_95_1d_historical": { "value": 0.0278, "unit": "ratio", "direction": "loss_positive" },
      "var_95_1d_parametric": { "value": 0.0323, "unit": "ratio", "direction": "loss_positive" }
    },
    "assumptions": [
      { "id": "A1", "text": "Risk-free rate 6.0% p.a., flat, /252 per trading day." },
      { "id": "A2", "text": "252 trading days per year." },
      { "id": "A3", "text": "Dividends reinvested at the ex-date close." },
      { "id": "A4", "text": "Benchmark is the NIFTY 50 price index; no TRI available." }
    ],
    "limitations": [
      { "id": "L1", "text": "One year of data in a single market regime; Sharpe standard error ≈ 1.0." },
      { "id": "L4", "text": "Benchmark is a price index and contains the stock itself." }
    ],
    "provenance": [
      { "data_source_id": 4, "tier": "T3", "file": "TCS.NS_price_history_2025-11-26_2026-11-26_1day_cd0858.csv" },
      { "data_source_id": 7, "tier": "T4", "file": "corporate_actions_2025-11-26_to_2026-11-26.csv" }
    ]
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** `risk_free_rate` 0–0.20; minimum 60 observations else `422`.
**Errors:** `400`, `404`, `422 VALIDATION_ERROR`, `503 DATA_UNAVAILABLE`.

---

## C. Mutual funds

### C.1 `GET /api/v1/funds`

| | |
|---|---|
| **Purpose** | List 3 covered schemes with NAV coverage |
| **Engine** | E3 (read model) |
| **Auth** | none |

**Response `200`**
```json
{
  "data": {
    "items": [
      {
        "fund_id": "120716",
        "name": "UTI Nifty 50 Index Fund - Direct Growth",
        "category": "index",
        "plan": "direct",
        "option": "growth",
        "nav_start_date": "2025-11-26",
        "nav_end_date": "2026-11-26",
        "nav_points": 247,
        "benchmark": "^NSEI",
        "benchmark_note": "NIFTY 50 price index only; TRI not available"
      }
    ],
    "count": 1
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** none. **Errors:** `500`.

### C.2 `GET /api/v1/funds/{fund_id}/nav`

| | |
|---|---|
| **Purpose** | NAV history for charting |
| **Engine** | E3 (read model) |
| **Auth** | none |

**Query:** `from`, `to`, `limit`, `offset`.

**Response `200`**
```json
{
  "data": {
    "fund_id": "120716",
    "currency": "INR",
    "units": "NAV per unit",
    "series": [{ "date": "2025-11-26", "nav": 183.1035 }, { "date": "2026-11-26", "nav": 182.365 }],
    "provenance": {
      "primary_source": "AMFI NAVAll snapshot 2026-11-26",
      "history_source": "api.mfapi.in (mirrors AMFI)",
      "reconciliation": "mfapi values match the AMFI snapshot exactly for this scheme",
      "tier": "T2/T3"
    }
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** `fund_id` exists; date range inside window.
**Errors:** `400`, `404`, `500`.

### C.3 `GET /api/v1/funds/{fund_id}/metrics`

| | |
|---|---|
| **Purpose** | Fund return vs NIFTY price index, tracking error, beta, correlation |
| **Engine** | E3 (`fund_checks`) |
| **Auth** | none |

**Response `200`**
```json
{
  "data": {
    "fund_id": "122639",
    "name": "Parag Parikh Flexi Cap - Direct Growth",
    "period": { "start": "2025-11-26", "end": "2026-11-26", "common_days": 246 },
    "metrics": {
      "fund_return": { "value": 0.0159, "unit": "ratio" },
      "benchmark_return": { "value": -0.0122, "unit": "ratio", "benchmark": "^NSEI", "benchmark_type": "price_index" },
      "excess_vs_price_index": { "value": 0.0281, "unit": "ratio" },
      "tracking_error_ann": { "value": 0.0691, "unit": "ratio" },
      "beta": { "value": 0.61, "unit": "ratio" },
      "correlation": { "value": 0.915, "unit": "ratio" },
      "fund_volatility_ann": { "value": 0.081, "unit": "ratio" }
    },
    "limitations": [
      { "id": "L4", "text": "True tracking difference vs NIFTY 50 TRI cannot be computed; TRI is not in the dataset." },
      { "id": "L12", "text": "Portfolio holdings not collected; beta interpretation is a hypothesis." }
    ]
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** `fund_id` exists; ≥ 60 common dates.
**Errors:** `404`, `422`, `503`.

---

## D. Engine 1 — Financial verification

### D.1 `POST /api/v1/verification/analyze`

| | |
|---|---|
| **Purpose** | Verify one structured financial claim against filed values |
| **Engine** | E1 |
| **Auth** | anonymous session (cookie created on first call) |
| **Async** | yes — returns `202` |

**Request** (`application/json`)
```json
{
  "claim_text": "TCS reported a net profit of 13,884 crore for Q2 FY27.",
  "instrument_symbol": "TCS.NS",
  "metric": "net_income",
  "claimed_value": 13884,
  "claimed_unit": "INR_crore",
  "period": { "label": "Q2 FY27", "start": "2026-07-01", "end": "2026-09-30" },
  "basis": "consolidated",
  "input_type": "structured"
}
```

| Field | Type | Required | Rules |
|---|---|---|---|
| `claim_text` | string | yes | 5–2,000 chars, sanitised |
| `instrument_symbol` | string | yes | must exist; MVP set: 5 stocks |
| `metric` | enum | yes | `revenue` \| `net_income` \| `eps_basic` |
| `claimed_value` | number | yes | finite; ≥ 0; ≤ 1e12 |
| `claimed_unit` | enum | yes | `INR_crore` \| `INR_per_share` \| `INR_lakh` \| `INR_million` |
| `period.start` / `period.end` | date | yes | must match a known quarter |
| `basis` | enum | no | `consolidated` (default) \| `standalone` |
| `input_type` | enum | no | `structured` (default) \| `free_text` (extraction first) |

**Response `202`**
```json
{
  "data": {
    "analysis_id": "6f1c2b7e-3a4d-4c1e-9f21-0b7d5c8a1e33",
    "engine": "E1",
    "status": "queued",
    "poll_url": "/api/v1/verification/6f1c2b7e-3a4d-4c1e-9f21-0b7d5c8a1e33",
    "estimated_seconds": 2
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** above table plus `SET` membership; unit/metric compatibility
(EPS must use `INR_per_share`); period must be `Q1 FY27` or `Q2 FY27` in the MVP.
**Errors:** `400 VALIDATION_ERROR`, `401 SESSION_REQUIRED`, `404 NOT_FOUND` (symbol),
`422 UNSUPPORTED_METRIC`, `429 RATE_LIMITED`, `500`, `502`.

### D.2 `GET /api/v1/verification/{analysis_id}`

| | |
|---|---|
| **Purpose** | Poll and retrieve the E1 verdict with page-level evidence |
| **Engine** | E1 |
| **Auth** | session owner only |

**Response `200` (succeeded)**
```json
{
  "data": {
    "analysis_id": "6f1c2b7e-3a4d-4c1e-9f21-0b7d5c8a1e33",
    "engine": "E1",
    "status": "succeeded",
    "methodology_version": "niv-1.0.0",
    "outcome": {
      "verdict": "SUPPORTED",
      "metric": "net_income",
      "claimed_value": 13884,
      "filed_value": 13884,
      "difference": 0,
      "difference_pct": 0,
      "tolerance": { "absolute": 0.5, "unit": "INR_crore", "relative_pct": 0.01 },
      "period_match": true,
      "basis_match": true,
      "verification_path": "exact_match_within_tolerance"
    },
    "evidence": [
      {
        "document_id": "b1a2c3d4-0000-4000-8000-000000000001",
        "title": "TCS Q2 FY27 financial results (Ind AS)",
        "doc_type": "financial_results",
        "publication_date": "2026-10-08",
        "page": 8,
        "line_item": "Profit attributable to shareholders of the Company",
        "snippet": "…placeholder illustrative excerpt, not a real quote…",
        "sha256": "9f2c…c41e",
        "source_url": "https://www.tcs.com/…",
        "source_tier": "T1"
      }
    ],
    "explanation": "The claimed figure matches the filed consolidated figure within the stated tolerance.",
    "limitations": [
      { "id": "L9", "text": "Some filings are scanned PDFs; figures were verified against rendered pages." }
    ],
    "assumptions": [],
    "input_hash": "sha256:7c1e…"
  },
  "meta": { "…": "standard envelope" }
}
```

`verdict` is **always** one of `SUPPORTED`, `CONTRADICTED`, `INCONCLUSIVE`. If the metric
or period is not covered, the status is `succeeded` with `verdict: "INCONCLUSIVE"` and a
`missing_data` array — never a fabricated answer.

`outcome.claimed_unit` is the comparison unit after normalization. For HTML filings,
`evidence[].page` is null and `evidence[].location` identifies the table and period
column. `vendor_context` gives the separate vendor amount and CSV coordinates when
available. `related_filings` gives filed reference and other-basis figures with their
own evidence. The claimed and filed values are comparable only when a definition and
basis match.

**Errors:** `401`, `403 NOT_OWNER`, `404`, `500`, `504`.

---

## E. Engine 2 — Claim and influencer analysis

### E.1 `POST /api/v1/claims/analyze`

| | |
|---|---|
| **Purpose** | Analyse promotional financial content: extract claims, detect risk indicators, verify numbers through E1/E3 |
| **Engine** | E2 (orchestrates E1/E3 for numeric claims) |
| **Auth** | anonymous session |
| **Async** | yes — `202` |

Accepts **either** JSON (text) **or** `multipart/form-data` (file/text). The two variants
share one endpoint so the client has one polling contract.

**Variant 1 — `application/json`**
```json
{
  "input_type": "text",
  "text": "Guaranteed 40% returns in 3 months! SEBI-registered advisory. Limited seats, act now.",
  "source_context": { "channel": "social_media", "declared_date": "2026-11-20" },
  "verify_numbers": true
}
```

**Variant 2 — `multipart/form-data`**
| Part | Type | Required | Rules |
|---|---|---|---|
| `file` | binary | conditional | PDF/PNG/JPEG, ≤ 10 MB, magic-byte checked |
| `text` | string | conditional | ≤ 20,000 chars |
| `source_context` | JSON string | no | `channel`, `declared_date` |
| `verify_numbers` | boolean | no | default `true` |

Exactly one of `file` or `text` must be supplied.

| Field | Rules |
|---|---|
| `input_type` | `text` \| `screenshot` \| `pdf`; inferred from the file when uploaded |
| `text` | 20–20,000 chars after sanitisation |
| `verify_numbers` | when false, numeric claims are extracted but not verified (marked `NOT_CHECKED`) |

**Response `202`**
```json
{
  "data": {
    "analysis_id": "0d9e8c7b-6a55-4f3e-8b21-7c6d5e4f3a2b",
    "engine": "E2",
    "status": "queued",
    "poll_url": "/api/v1/claims/0d9e8c7b-6a55-4f3e-8b21-7c6d5e4f3a2b",
    "upload_id": "5c4b3a29-1f0e-4d3c-9b8a-7f6e5d4c3b2a",
    "estimated_seconds": 12
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** content type allow-list; size; magic bytes; page cap 40; text caps;
`source_context.channel` ∈ `{social_media, messaging_app, video, news, company_release, other}`.
**Errors:** `400`, `401`, `413 FILE_TOO_LARGE`, `415 UNSUPPORTED_MEDIA_TYPE`,
`422 NO_FINANCIAL_CLAIM_FOUND`, `429`, `500`, `502`, `504`.

### E.2 `GET /api/v1/claims/{analysis_id}`

| | |
|---|---|
| **Purpose** | Poll and retrieve extracted claims, indicators and evidence status |
| **Engine** | E2 |
| **Auth** | session owner only |

**Response `200` (succeeded)**
```json
{
  "data": {
    "analysis_id": "0d9e8c7b-6a55-4f3e-8b21-7c6d5e4f3a2b",
    "engine": "E2",
    "status": "succeeded",
    "methodology_version": "niv-1.0.0",
    "extraction": {
      "input_type": "text",
      "text_source": "user_text",
      "char_count": 96,
      "claimed_entities": [
        { "text": "SEBI-registered advisory", "type": "registration_claim", "span": [44, 68] }
      ]
    },
    "claims": [
      {
        "claim_id": "c1",
        "claim_text": "Guaranteed 40% returns in 3 months",
        "claim_category": "return_promise",
        "claimed_value": 0.40,
        "claimed_unit": "percent",
        "claimed_period_months": 3,
        "instrument_symbol": null,
        "verification": { "status": "NOT_VERIFIABLE", "reason": "no instrument or product specified" }
      }
    ],
    "risk_indicators": [
      {
        "code": "GUARANTEED_RETURN",
        "severity": "high",
        "span": [0, 32],
        "trigger_text": "Guaranteed 40% returns",
        "rule_id": "E2-R01",
        "explanation": "Indian securities returns cannot be guaranteed; the phrase promises certainty."
      },
      {
        "code": "URGENCY_PRESSURE",
        "severity": "medium",
        "span": [73, 96],
        "trigger_text": "Limited seats, act now",
        "rule_id": "E2-R05",
        "explanation": "Time pressure discourages independent checking."
      }
    ],
    "missing_disclosures": [
      { "code": "NO_RISK_DISCLOSURE", "text": "No risk warning, no scheme details, no registration number." }
    ],
    "numbers_checked": [],
    "summary": "Three promotional indicators were found. The return promise cannot be tied to any security, so no numerical verification was possible.",
    "limitations": [
      { "id": "L10", "text": "No curated claim corpus exists; language rules are a documented heuristic, not a trained classifier." },
      { "id": "L13", "text": "This analysis assesses content, not the identity or intent of any person. It is not a finding of fraud." }
    ]
  },
  "meta": {
    "request_id": "req_…",
    "generated_at": "…",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "This tool analyses content. It does not determine whether any person or entity has committed fraud or violated the law."
    ]
  }
}
```

**Errors:** `401`, `403`, `404`, `500`, `504`.

---

## F. Engine 3 — Risk and return

### F.1 `POST /api/v1/risk/analyze`

| | |
|---|---|
| **Purpose** | Run a parameterised risk/return analysis and persist it |
| **Engine** | E3 |
| **Auth** | anonymous session |
| **Async** | yes — `202` |

> For the default one-year, one-instrument case the client should use
> `GET /market/{symbol}/metrics` (synchronous, cached). This endpoint exists for custom
> windows, custom risk-free rates and reproducible stored analyses.

**Request**
```json
{
  "instrument_symbol": "INFY.NS",
  "from": "2025-11-26",
  "to": "2026-11-26",
  "benchmark_symbol": "^NSEI",
  "risk_free_rate": 0.06,
  "include": ["returns", "volatility", "sharpe", "beta", "drawdown", "var", "anomalies", "event_study"],
  "event_window": { "pre": 5, "post": 5 }
}
```

| Field | Required | Rules |
|---|---|---|
| `instrument_symbol` | yes | must exist |
| `from` / `to` | no | default full window; must be inside it; ≥ 60 returns |
| `benchmark_symbol` | no | default `^NSEI`; only the price index is available |
| `risk_free_rate` | no | 0–0.20, default 0.06 |
| `include` | no | subset of the enum list; default all |
| `event_window` | no | `pre`/`post` 1–20, default 5 |

**Response `202`**
```json
{
  "data": {
    "analysis_id": "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d",
    "engine": "E3",
    "status": "queued",
    "poll_url": "/api/v1/risk/9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d"
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** above; unsupported `include` token → `VALIDATION_ERROR`;
`risk_free_rate` range; insufficient returns → `422`.
**Errors:** `400`, `401`, `404`, `422`, `429`, `500`.

### F.2 `GET /api/v1/risk/{analysis_id}`

| | |
|---|---|
| **Purpose** | Retrieve stored E3 output: metrics, series references, anomalies, event study |
| **Engine** | E3 |
| **Auth** | session owner only |

**Response `200` (succeeded)**
```json
{
  "data": {
    "analysis_id": "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d",
    "engine": "E3",
    "status": "succeeded",
    "methodology_version": "niv-1.0.0",
    "period": { "start": "2025-11-26", "end": "2026-11-26", "n_returns": 247 },
    "metrics": { "ann_volatility": 0.3206, "sharpe": -0.7646, "beta": 0.6755, "max_drawdown": -0.4042, "var_95_1d_historical": 0.0331 },
    "anomalies": { "count": 15, "by_test": { "return_3sigma": 4, "volume_spike_3sigma_60d": 7, "range_outlier_3sigma": 4 }, "items_url": "/api/v1/anomalies?symbol=INFY.NS" },
    "event_study": { "events": 1, "windows": ["(0,+1)", "(-5,+5)"], "items": [] },
    "assumptions": [{ "id": "A1", "text": "…" }],
    "limitations": [{ "id": "L2", "text": "Seven usable events; not enough for inference." }],
    "provenance": [{ "data_source_id": 4, "tier": "T3", "file": "INFY.NS_price_history_…csv" }]
  },
  "meta": { "…": "standard envelope" }
}
```

**Errors:** `401`, `403`, `404`, `500`, `504`.

### F.3 `GET /api/v1/anomalies`

| | |
|---|---|
| **Purpose** | Filter the 69 verified anomaly flags and their attribution |
| **Engine** | E3 (read model over E3 + E1 attribution) |
| **Auth** | none |

**Query:** `symbol` (optional), `test` (optional enum), `classification` (optional:
`explained_by_disclosure` \| `explained_by_corporate_action` \| `unexplained` \| `n_a`),
`from`, `to`, `min_abs_z`, `limit`, `offset`.

**Response `200`**
```json
{
  "data": {
    "items": [
      {
        "anomaly_id": 412,
        "symbol": "INFY.NS",
        "date": "2026-10-23",
        "test": "range_outlier_3sigma",
        "value": 0.061,
        "z_score": 9.7,
        "classification": "explained_by_disclosure",
        "explanation": "Range outlier on the Q2 FY27 results publication date.",
        "disclosure_ref": "INFY Q2 FY27 results (2026-10-23, rel 0 td)",
        "ex_date_ref": null,
        "data_quality_note": null,
        "provenance": { "source_file": "INFY.NS_price_history_…csv", "source_row": 233 }
      }
    ],
    "count": 1,
    "classification_totals": { "explained_by_disclosure": 11, "explained_by_corporate_action": 3, "unexplained": 46, "n_a": 9 }
  },
  "meta": { "…": "standard envelope", "disclaimers": ["Unexplained means no event data was collected, not that no cause exists."] }
}
```

**Validation:** enum filters; `min_abs_z` ≥ 0; date range; `limit` 1–500.
**Errors:** `400`, `404` (unknown symbol), `500`.

---

## G. Engine 4 — Reports

### G.1 `POST /api/v1/reports/generate`

| | |
|---|---|
| **Purpose** | Compose an investor report from stored engine outputs |
| **Engine** | E4 |
| **Auth** | anonymous session; all referenced analyses must belong to it |
| **Async** | yes — `202` |

**Request**
```json
{
  "title": "TCS Q2 FY27 claim check",
  "analysis_refs": [
    { "engine": "E1", "analysis_id": "6f1c2b7e-3a4d-4c1e-9f21-0b7d5c8a1e33" },
    { "engine": "E3", "analysis_id": "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d" }
  ],
  "sections": ["summary", "claim_assessment", "historical_performance", "risk", "limitations", "sources"],
  "format": "html"
}
```

| Field | Required | Rules |
|---|---|---|
| `analysis_refs` | yes | 1–5 refs; each must exist, be `succeeded`, be owned by the session, and have a matching `engine` |
| `sections` | no | subset of the enum; default all |
| `format` | no | `html` (default); `pdf` is future |
| `title` | no | 3–120 chars; sanitised |

**Response `202`**
```json
{
  "data": {
    "report_id": "e5d4c3b2-a190-4f8e-a7d6-c5b4a3928170",
    "status": "queued",
    "poll_url": "/api/v1/reports/e5d4c3b2-a190-4f8e-a7d6-c5b4a3928170"
  },
  "meta": { "…": "standard envelope" }
}
```

**Validation:** refs must be `succeeded` (else `422 VALIDATION_ERROR` with the failing
id); duplicate refs rejected; session ownership enforced.
**Errors:** `400`, `401`, `403`, `404`, `422`, `429`, `500`, `502`, `504`.

### G.2 `GET /api/v1/reports/{report_id}`

| | |
|---|---|
| **Purpose** | Retrieve the composed report as structured JSON (and rendered HTML on request) |
| **Engine** | E4 |
| **Auth** | owner session, or anyone holding the unlisted UUID (share-by-link) |

**Response `200` (succeeded)**
```json
{
  "data": {
    "report_id": "e5d4c3b2-a190-4f8e-a7d6-c5b4a3928170",
    "status": "succeeded",
    "title": "TCS Q2 FY27 claim check",
    "generated_at": "2026-11-29T10:17:41Z",
    "methodology_version": "niv-1.0.0",
    "sections": [
      {
        "id": "summary",
        "heading": "Summary",
        "body": "The claimed Q2 FY27 net profit matches the filed consolidated figure. Historical performance over the study window was negative with high volatility. Two limitations apply.",
        "facts_used": ["E1.outcome.filed_value", "E3.metrics.total_return", "E3.metrics.ann_volatility"]
      },
      {
        "id": "claim_assessment",
        "heading": "Claim assessment",
        "verdict": "SUPPORTED",
        "body": "…",
        "evidence_refs": ["document:b1a2c3d4/…/p8"]
      }
    ],
    "sources": [
      { "type": "filing", "document_id": "b1a2c3d4-…", "title": "TCS Q2 FY27 financial results", "page": 8, "sha256": "9f2c…c41e", "source_url": "https://www.tcs.com/…" },
      { "type": "vendor_data", "tier": "T3", "file": "TCS.NS_price_history_…csv", "retrieved_at": "2026-11-27T06:31:00Z" }
    ],
    "limitations": [{ "id": "L1", "text": "…" }, { "id": "L4", "text": "…" }],
    "disclaimers": ["Educational information only. Not investment advice. Historical figures do not predict future outcomes."],
    "numeric_guard": { "checked": true, "violations": 0 },
    "render_url": "/api/v1/reports/e5d4c3b2-a190-4f8e-a7d6-c5b4a3928170?format=html"
  },
  "meta": { "…": "standard envelope" }
}
```

`numeric_guard.violations > 0` can never be returned to a client: the job fails instead
(`500`, internal error logged). This is a hard invariant.

Report sections can include the analysis UUID within each `facts_used` reference to
distinguish multiple results from the same engine. HTML renders the stored sections and
sources. The unlisted link returns `404` after the report's stored expiry.

**Errors:** `404`, `500`, `504`.

---

## H. Optional and future endpoints (not in MVP)

| Method | Path | Why deferred |
|---|---|---|
| GET | `/api/v1/documents/{document_id}` | Page-image viewer; needs stored page images |
| GET | `/api/v1/documents/{document_id}/pages/{page}` | Same |
| GET | `/api/v1/search?q=` | Full-text search across claims and documents |
| POST | `/api/v1/claims/analyze-url` | Fetching remote content introduces SSRF and copyright issues |
| GET | `/api/v1/reports/{id}/pdf` | Needs WeasyPrint/Chromium on Render |
| POST/GET | `/api/v1/watchlist` | Requires accounts |
| GET | `/api/v1/methodology/{version}` | Methodology served as data |
| POST | `/api/v1/admin/seed` | Seed is a CLI job, never a public endpoint |
| GET | `/api/v1/events` | Full announcement calendar (not collected) |
| WS | `/ws/analyses/{id}` | Replaces polling; not needed at MVP volume |

---

## I. Contract-to-engine map

| Endpoint | Engine | Writes |
|---|---|---|
| `/health` | — | — |
| `/system/status` | — | — |
| `/instruments`, `/instruments/{symbol}` | E3 read model | — |
| `/market/{symbol}/history`, `/metrics` | E3 | optional cached analysis |
| `/funds*` | E3 read model | — |
| `/verification/analyze` + `GET` | E1 | `analysis_results`, `financial_claims` |
| `/claims/analyze` + `GET` | E2 (calls E1/E3) | `uploaded_content`, `analysis_results`, `financial_claims` |
| `/risk/analyze` + `GET` | E3 | `analysis_results` |
| `/anomalies` | E3 + E1 attribution read model | — |
| `/reports/generate` + `GET` | E4 | `reports` |

**Stable invariants the frontend can rely on**

1. Every analysis retrieval returns the same `status` enum.
2. `verdict` is only `SUPPORTED | CONTRADICTED | INCONCLUSIVE`.
3. A number is always `{ value, unit }`, never a formatted string.
4. `meta.disclaimers` is always an array (possibly empty for pure reads).
5. Error responses never contain internal provider text.
6. `methodology_version` changes only when a calculation rule changes.
