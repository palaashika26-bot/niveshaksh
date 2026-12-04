# 03 — Database Schema (PostgreSQL 16)

**Project:** Niveshaksh
**Version:** 1.0 (design only — no migrations in this task)
**Date:** 29 November 2026
**Status:** baseline for Phase 3

---

## 1. Design principles

1. **Provenance is a column, not a comment.** Every evidential value carries
   `data_source_id`, and either `source_file` + `source_row` (vendor CSV) or
   `document_id` + `page` (filing). This mirrors the research CSVs, which already carry
   `source_file`/`source_row` on every row.
2. **Never blend filed and vendor values.** They are separate rows distinguished by
   `statement_type`, so a contradiction remains visible.
3. **Numbers are `numeric`, never `float`.** Money, prices and ratios are `numeric(p,s)`;
   floating point is only used inside calculations, not storage.
4. **Raw input is preserved.** A claim's original text and any uploaded bytes are stored
   before extraction, so an extraction error can be audited.
5. **Results are immutable.** `analysis_results.output` and `reports.sections` are
   written once; a re-run creates a new row. `methodology_version` records which rules
   produced them.
6. **Practical normalisation.** 16 tables, no over-decomposition. Enumerations are
   PostgreSQL `enum` types where the set is stable; free-text codes where labels may
   evolve.
7. **Deletion is deliberate.** Uploads expire; analyses and reports have retention
   timestamps. Nothing is silently overwritten.

---

## 2. Enumerated types

| Type | Values |
|---|---|
| `instrument_type` | `stock`, `index` |
| `adjustment_status` | `raw`, `split_adjusted`, `total_return` |
| `action_type` | `cash_dividend`, `split`, `bonus` |
| `doc_type` | `financial_results`, `press_release`, `investor_presentation`, `earnings_transcript`, `annual_report`, `media_release`, `other` |
| `extraction_status` | `pending`, `extracted`, `ocr_required`, `failed` |
| `metric_code` | `revenue`, `net_income`, `eps_basic`, `eps_diluted`, `total_income`, `pat_owners`, `pat_incl_nci`, `ebitda` |
| `unit_code` | `INR_crore`, `INR_per_share`, `INR_lakh`, `INR_million`, `percent`, `ratio`, `index_points`, `shares` |
| `basis_code` | `consolidated`, `standalone` |
| `statement_type` | `as_filed`, `vendor_standardised` |
| `verification_status` | `verified`, `differs`, `different_basis`, `not_verifiable`, `unverified` |
| `claim_category` | `financial_figure`, `return_promise`, `fund_performance`, `registration_claim`, `risk_omission`, `other` |
| `verdict` | `supported`, `contradicted`, `inconclusive` |
| `engine_code` | `E1`, `E2`, `E3`, `E4` |
| `job_status` | `queued`, `running`, `succeeded`, `failed` |
| `anomaly_test` | `return_3sigma`, `volume_spike_3sigma_60d`, `range_outlier_3sigma` |
| `anomaly_class` | `explained_by_disclosure`, `explained_by_corporate_action`, `unexplained`, `n_a` |
| `source_tier` | `T1`, `T2`, `T3`, `T4`, `T5` |
| `text_source` | `user_text`, `pymupdf`, `ocr`, `manual` |

---

## 3. Tables

### 3.1 `data_sources` — source catalogue

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `smallserial` | PK | Referenced everywhere as `data_source_id` |
| `code` | `text` | NOT NULL, UNIQUE | e.g. `yahoo_ohlcv`, `mfapi_nav`, `amfi_snapshot`, `vendor_financials`, `company_filing` |
| `name` | `text` | NOT NULL | Human label shown in the UI |
| `source_type` | `text` | NOT NULL | `vendor`, `official_body`, `primary_filing`, `secondary`, `user_input`, `llm_extraction` |
| `tier` | `source_tier` | NOT NULL | T1–T5 per the research provenance model |
| `base_url` | `text` | NULL | Origin of the data |
| `local_reference` | `text` | NULL | Dataset-relative path or manifest entry |
| `retrieved_at` | `timestamptz` | NULL | When the data was collected |
| `notes` | `text` | NULL | e.g. "NSE/BSE APIs return 403 from collection network" |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Seeded rows (fixed):** `company_filing` T1, `amfi_snapshot` T2, `yahoo_ohlcv` T3,
`mfapi_nav` T3, `vendor_financials` T3, `yahoo_corporate_actions` T4,
`user_input` T5, `llm_extraction` T5. LLM output stays labelled as unverified extraction.

### 3.2 `users` — reserved for post-MVP accounts

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | |
| `email` | `citext` | UNIQUE, NOT NULL | |
| `display_name` | `text` | NULL | |
| `role` | `text` | NOT NULL DEFAULT `'investor'` | `investor`, `admin` |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |
| `last_seen_at` | `timestamptz` | NULL | |

> **MVP:** untouched. Ownership uses `session_id` (a UUID from the httpOnly cookie).
> The table exists so adding accounts later does not require a redesign of `analyses`
> (`session_id` can be backfilled to `user_id`).

### 3.3 `instruments`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `symbol` | `text` | PK | `RELIANCE.NS`, `^NSEI` |
| `name` | `text` | NOT NULL | |
| `instrument_type` | `instrument_type` | NOT NULL | |
| `exchange` | `text` | NOT NULL | `NSE` |
| `currency` | `char(3)` | NOT NULL DEFAULT `'INR'` | |
| `benchmark_symbol` | `text` | FK → `instruments(symbol)` NULL | Stock → `^NSEI` |
| `is_active` | `boolean` | NOT NULL DEFAULT true | |
| `data_source_id` | `smallint` | FK → `data_sources(id)` NULL | |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Indexes:** `idx_instruments_type (instrument_type)`.

### 3.4 `market_prices`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `symbol` | `text` | NOT NULL, FK → `instruments(symbol)` ON DELETE RESTRICT | |
| `trade_date` | `date` | NOT NULL | |
| `open` | `numeric(14,4)` | NOT NULL, CHECK > 0 | |
| `high` | `numeric(14,4)` | NOT NULL, CHECK >= `low` | |
| `low` | `numeric(14,4)` | NOT NULL, CHECK > 0 | |
| `close` | `numeric(14,4)` | NOT NULL, CHECK > 0 | |
| `volume` | `bigint` | NOT NULL, CHECK >= 0 | |
| `adjustment_status` | `adjustment_status` | NOT NULL DEFAULT `'raw'` | Source is unadjusted close |
| `data_source_id` | `smallint` | NOT NULL, FK → `data_sources(id)` | |
| `source_file` | `text` | NOT NULL | Exact CSV name |
| `source_row` | `integer` | NOT NULL | 1-based file line |
| `ingested_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Constraints:** `UNIQUE (symbol, trade_date, adjustment_status)`.
**Indexes:** `idx_prices_symbol_date (symbol, trade_date DESC)`; `idx_prices_date (trade_date)`.
**Checks:** `high >= GREATEST(open, close, low)`, `low <= LEAST(open, close, high)`.

### 3.5 `corporate_actions` — required by Engine 3's total-return adjustment

*(Not in the original 13-table list; added because TR cannot be reproduced without it.)*

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `symbol` | `text` | NOT NULL, FK → `instruments(symbol)` | |
| `action_type` | `action_type` | NOT NULL | All 9 rows are `cash_dividend` |
| `amount_per_share` | `numeric(12,4)` | NOT NULL, CHECK >= 0 | INR |
| `ex_date` | `date` | NOT NULL | |
| `record_date` | `date` | NULL | Not collected |
| `data_source_id` | `smallint` | NOT NULL, FK → `data_sources(id)` | T4 secondary |
| `source_file` | `text` | NOT NULL | |
| `verified` | `boolean` | NOT NULL DEFAULT false | 2 of 9 verified against filings (L5) |
| `verified_note` | `text` | NULL | Which filing/page confirmed it |

**Constraints:** `UNIQUE (symbol, action_type, ex_date)`.

### 3.6 `fund_schemes`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `fund_id` | `text` | PK | AMFI scheme code, e.g. `120716` |
| `name` | `text` | NOT NULL | |
| `amc` | `text` | NULL | |
| `category` | `text` | NOT NULL | `index`, `flexi_cap` |
| `plan` | `text` | NOT NULL | `direct` |
| `option` | `text` | NOT NULL | `growth` |
| `benchmark_symbol` | `text` | FK → `instruments(symbol)` NULL | `^NSEI` price index |
| `benchmark_note` | `text` | NOT NULL | "TRI not available" |
| `data_source_id` | `smallint` | FK → `data_sources(id)` | |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

### 3.7 `fund_nav`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `fund_id` | `text` | NOT NULL, FK → `fund_schemes(fund_id)` | |
| `nav_date` | `date` | NOT NULL | |
| `nav` | `numeric(14,4)` | NOT NULL, CHECK > 0 | |
| `data_source_id` | `smallint` | NOT NULL, FK → `data_sources(id)` | |
| `source_file` | `text` | NOT NULL | |
| `source_row` | `integer` | NOT NULL | |

**Constraints:** `UNIQUE (fund_id, nav_date)`.
**Indexes:** `idx_nav_fund_date (fund_id, nav_date DESC)`.

### 3.8 `company_documents`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | |
| `symbol` | `text` | FK → `instruments(symbol)` NULL | Null only if company not listed in the universe |
| `company_name` | `text` | NOT NULL | |
| `doc_type` | `doc_type` | NOT NULL | |
| `title` | `text` | NOT NULL | From the manifest |
| `reporting_period` | `text` | NULL | `Q2 FY27 (Jul-Sep 2026)` |
| `period_end` | `date` | NULL | Derived where known |
| `publication_date` | `date` | NOT NULL | Manifest `publication_date` |
| `data_source_id` | `smallint` | NOT NULL, FK → `data_sources(id)` | T1 |
| `source_url` | `text` | NOT NULL | Publisher URL for the "View original" link |
| `local_path` | `text` | NULL | Dataset-relative path; local seeding only |
| `sha256` | `char(64)` | NOT NULL, UNIQUE | Integrity anchor (21/21 verified) |
| `size_bytes` | `bigint` | NOT NULL | |
| `mime_type` | `text` | NOT NULL | `application/pdf`, `text/html` |
| `page_count` | `smallint` | NULL | |
| `extraction_status` | `extraction_status` | NOT NULL DEFAULT `'pending'` | `ocr_required` for scans like HDFC (L9) |
| `text_sha256` | `char(64)` | NULL | Hash of concatenated page text |
| `extraction_notes` | `text` | NULL | e.g. "text layer misreads digits; values verified on rendered page" |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Indexes:** `idx_docs_symbol_period (symbol, period_end)`, `idx_docs_publication (publication_date)`.

> The PDFs themselves are **not** stored in PostgreSQL and are **not** deployed. Only
> metadata, hashes and page text are stored (architecture decision D2).

### 3.9 `document_pages` — page text for citations

*(Added so evidence can cite a page without shipping the PDF.)*

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `document_id` | `uuid` | NOT NULL, FK → `company_documents(id)` ON DELETE CASCADE | |
| `page_number` | `smallint` | NOT NULL, CHECK > 0 | 1-based |
| `text` | `text` | NOT NULL | Extracted text (or OCR output) |
| `char_count` | `integer` | NOT NULL | |
| `extraction_method` | `text_source` | NOT NULL | `pymupdf` or `ocr` |

**Constraints:** `UNIQUE (document_id, page_number)`.
**Indexes:** GIN on `to_tsvector('english', text)` — future full-text evidence search.

### 3.10 `financial_metrics` — filed and vendor figures side by side

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `symbol` | `text` | NOT NULL, FK → `instruments(symbol)` | |
| `metric_code` | `metric_code` | NOT NULL | |
| `value` | `numeric(20,4)` | NULL | NULL only when genuinely not verifiable |
| `unit` | `unit_code` | NOT NULL | |
| `period_label` | `text` | NOT NULL | `Q1 FY27`, `Q2 FY27` |
| `period_start` | `date` | NOT NULL | 2026-07-01 |
| `period_end` | `date` | NOT NULL | 2026-09-30 |
| `basis` | `basis_code` | NOT NULL DEFAULT `'consolidated'` | |
| `statement_type` | `statement_type` | NOT NULL | `as_filed` or `vendor_standardised` |
| `variant` | `text` | NOT NULL DEFAULT `'primary'` | `primary`, `derived`, `reference`, `alternative_basis` |
| `document_id` | `uuid` | FK → `company_documents(id)` NULL | Required for `as_filed` primary values |
| `page` | `smallint` | NULL | Page of the cited line |
| `line_item` | `text` | NULL | Exact filed caption |
| `data_source_id` | `smallint` | NOT NULL, FK → `data_sources(id)` | |
| `source_file` | `text` | NULL | Vendor CSV |
| `source_row` | `integer` | NULL | |
| `source_column` | `text` | NULL | e.g. `netIncome` |
| `verification_status` | `verification_status` | NOT NULL | |
| `tolerance_abs` | `numeric(12,4)` | NULL | 0.5 crore / 0.005 EPS |
| `superseded_by` | `bigint` | FK → `financial_metrics(id)` NULL | Never delete corrections |
| `notes` | `text` | NULL | e.g. "includes exceptional items" |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Constraints:** `UNIQUE (symbol, metric_code, period_end, basis, statement_type, variant)`.
**Indexes:** `idx_metrics_lookup (symbol, metric_code, period_end, basis)`,
`idx_metrics_metric (metric_code, period_end)`.

**Why `variant` exists:** the research has three revenue rows for Reliance in one quarter
(filed RfO ₹332,861 cr, derived ₹330,601 cr after excise, and the vendor value) and a
standalone reference PAT for HDFC and ICICI. A plain unique key would either lose
evidence or force deletion of a legitimate alternative reading.

**Rules enforced at seed time (not by the DB):**
- `statement_type='as_filed'` must have `document_id`, `page` and `line_item`.
- EPS must use `INR_per_share`; revenue and profit `INR_crore`.
- A `vendor_standardised` row must never be the sole basis of an E1 verdict.

### 3.11 `uploaded_content`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | |
| `session_id` | `uuid` | NOT NULL | Anonymous owner |
| `kind` | `text` | NOT NULL, CHECK IN (`text`,`screenshot`,`pdf`) | |
| `original_filename` | `text` | NULL | Sanitised; never used as a path |
| `mime_type` | `text` | NOT NULL | Validated by magic bytes |
| `size_bytes` | `integer` | NOT NULL, CHECK BETWEEN 1 AND 10485760 | 10 MB |
| `sha256` | `char(64)` | NOT NULL | Dedupe + audit |
| `content` | `bytea` | NULL | Bytes for file inputs; NULL for text |
| `extracted_text` | `text` | NULL | |
| `text_source` | `text_source` | NULL | |
| `page_count` | `smallint` | NULL | |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |
| `expires_at` | `timestamptz` | NOT NULL DEFAULT now() + interval '30 days' | Retention job |

**Indexes:** `idx_upload_session (session_id, created_at DESC)`, `idx_upload_sha (sha256)`.

### 3.12 `financial_claims`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | |
| `analysis_id` | `uuid` | NOT NULL, FK → `analysis_results(id)` ON DELETE CASCADE | |
| `upload_id` | `uuid` | FK → `uploaded_content(id)` NULL | |
| `source_text` | `text` | NOT NULL | Verbatim content containing the claim |
| `claim_text` | `text` | NOT NULL | Extracted sentence |
| `span_start` | `integer` | NULL | Character offsets for highlighting |
| `span_end` | `integer` | NULL | |
| `claim_category` | `claim_category` | NOT NULL | |
| `claimed_metric` | `text` | NULL | Free text; mapped to `metric_code` when possible |
| `claimed_value` | `numeric(20,4)` | NULL | Parsed number |
| `claimed_unit` | `unit_code` | NULL | |
| `claimed_period_label` | `text` | NULL | As stated by the claim |
| `period_start` / `period_end` | `date` | NULL | Resolved period |
| `symbol` | `text` | FK → `instruments(symbol)` NULL | |
| `company_text` | `text` | NULL | If no symbol could be resolved |
| `extraction_method` | `text` | NOT NULL | `regex`, `llm`, `manual` |
| `extraction_confidence` | `numeric(3,2)` | CHECK BETWEEN 0 AND 1 | |
| `verification_status` | `text` | NOT NULL | `SUPPORTED`, `CONTRADICTED`, `INCONCLUSIVE`, `NOT_CHECKED`, `NOT_VERIFIABLE` |
| `verification_detail` | `jsonb` | NULL | Pointer to the E1 analysis + filed value used |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Indexes:** `idx_claims_analysis (analysis_id)`, `idx_claims_symbol (symbol, claimed_metric)`.

### 3.13 `analysis_results` — one row per engine job

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | The `analysis_id` in the API |
| `engine` | `engine_code` | NOT NULL | |
| `analysis_type` | `text` | NOT NULL | `verification`, `claim_analysis`, `risk`, `report_input` |
| `status` | `job_status` | NOT NULL DEFAULT `'queued'` | |
| `session_id` | `uuid` | NOT NULL | Ownership |
| `input_hash` | `char(71)` | NOT NULL | `sha256:` + hex of canonical input |
| `input_refs` | `jsonb` | NOT NULL | Symbols, dates, upload id, claim id |
| `output` | `jsonb` | NULL | Validated engine response body |
| `methodology_version` | `text` | NOT NULL | `niv-1.0.0` |
| `assumptions` | `jsonb` | NOT NULL DEFAULT `'[]'` | A1–A6 / E1–E4 as applicable |
| `limitations` | `jsonb` | NOT NULL DEFAULT `'[]'` | L-codes |
| `error_code` | `text` | NULL | Stable code from the API contract |
| `user_message` | `text` | NULL | Safe, human-readable |
| `internal_detail` | `text` | NULL | Logs only; never returned |
| `started_at` / `completed_at` | `timestamptz` | NULL | |
| `duration_ms` | `integer` | NULL | |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Indexes:** `idx_analysis_session (session_id, created_at DESC)`,
`idx_analysis_status (status, created_at)` (crash-recovery sweep),
`idx_analysis_hash (input_hash)` (caching identical requests in MVP).

### 3.14 `anomalies`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigserial` | PK | |
| `symbol` | `text` | NOT NULL, FK → `instruments(symbol)` | Includes `^NSEI` rows |
| `trade_date` | `date` | NOT NULL | |
| `test` | `anomaly_test` | NOT NULL | |
| `value` | `numeric(14,6)` | NOT NULL | Return, volume or range value |
| `z_score` | `numeric(10,4)` | NOT NULL | |
| `classification` | `anomaly_class` | NOT NULL | |
| `explanation` | `text` | NULL | Human-readable |
| `disclosure_ref` | `text` | NULL | `INFY Q2 FY27 results (rel 0 td)` |
| `ex_date_ref` | `text` | NULL | |
| `nifty_z_same_day` | `numeric(10,4)` | NULL | |
| `other_symbols_same_day` | `text` | NULL | Cluster hint |
| `method` | `text` | NOT NULL | Threshold description |
| `data_quality_note` | `text` | NULL | Suspected vendor error flags |
| `source_file` | `text` | NOT NULL | |
| `source_row` | `integer` | NOT NULL | |
| `methodology_version` | `text` | NOT NULL | |

**Constraints:** `UNIQUE (symbol, trade_date, test)`.
**Indexes:** `idx_anomaly_date (trade_date DESC)`, `idx_anomaly_class (classification)`,
`idx_anomaly_symbol (symbol, trade_date DESC)`.

### 3.15 `reports`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK DEFAULT gen_random_uuid() | `report_id` |
| `session_id` | `uuid` | NOT NULL | Owner |
| `title` | `text` | NOT NULL | Sanitised, 3–120 chars |
| `status` | `job_status` | NOT NULL DEFAULT `'queued'` | |
| `analysis_refs` | `jsonb` | NOT NULL | `[{engine, analysis_id}]` |
| `sections` | `jsonb` | NULL | Rendered section objects (validated) |
| `sources` | `jsonb` | NOT NULL DEFAULT `'[]'` | Filing + vendor references |
| `limitations` | `jsonb` | NOT NULL DEFAULT `'[]'` | |
| `disclaimers` | `jsonb` | NOT NULL | Fixed wording array |
| `numeric_guard` | `jsonb` | NULL | `{checked, violations, allowed_numbers_hash}` |
| `methodology_version` | `text` | NOT NULL | |
| `error_code` / `user_message` | `text` | NULL | |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |
| `completed_at` | `timestamptz` | NULL | |
| `expires_at` | `timestamptz` | NOT NULL DEFAULT now() + interval '90 days' | |

**Constraint:** `numeric_guard->>'violations' = '0'` for any row with `status='succeeded'`
(expressed as a `CHECK` on the finished row).

### 3.16 `claim_corpus_items` — E2 demonstration corpus (empty until curated)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `uuid` | PK | |
| `source_url` | `text` | NOT NULL, UNIQUE | Real public post only |
| `platform` | `text` | NOT NULL | `x`, `youtube`, `telegram`, `news`, `forum` |
| `published_at` | `date` | NOT NULL | |
| `author_display_name` | `text` | NULL | **Not** used to accuse anyone |
| `raw_text` | `text` | NOT NULL | Preserved, not paraphrased |
| `screenshot_sha256` | `char(64)` | NULL | Integrity of the captured image |
| `local_snapshot_path` | `text` | NULL | Local-only |
| `is_demo` | `boolean` | NOT NULL DEFAULT true | Clearly labelled in the UI |
| `collected_by` | `text` | NULL | Provenance of the curation |
| `created_at` | `timestamptz` | NOT NULL DEFAULT now() | |

**Rules:** only real, publicly accessible posts with a URL and date. No invented content.
The table is empty at MVP launch unless the corpus is collected (open decision AD1).

---

## 4. Relationships

```mermaid
erDiagram
    data_sources ||--o{ instruments : "catalogues"
    data_sources ||--o{ market_prices : "supplies"
    data_sources ||--o{ fund_schemes : "supplies"
    data_sources ||--o{ fund_nav : "supplies"
    data_sources ||--o{ corporate_actions : "supplies"
    data_sources ||--o{ company_documents : "supplies"
    data_sources ||--o{ financial_metrics : "supplies"

    instruments ||--o{ market_prices : "has"
    instruments ||--o{ corporate_actions : "has"
    instruments ||--o{ financial_metrics : "reports"
    instruments ||--o{ anomalies : "flags"
    instruments ||--o{ company_documents : "publishes"
    instruments ||--o{ financial_claims : "refers_to"

    fund_schemes ||--o{ fund_nav : "daily_nav"

    company_documents ||--o{ document_pages : "contains"
    company_documents ||--o{ financial_metrics : "evidence_for"

    analysis_results ||--o{ financial_claims : "extracts"
    analysis_results ||--o{ reports : "feeds"

    uploaded_content ||--o{ financial_claims : "source_of"

    users ||--o{ analysis_results : "future_owner"
    users ||--o{ reports : "future_owner"
```

**Cardinalities worth stating explicitly**

| Relationship | Cardinality | Meaning |
|---|---|---|
| instrument → prices | 1 : 248–249 | One bar per instrument per trading date |
| instrument → metrics | 1 : N | Several metrics, quarters, bases and variants |
| document → pages | 1 : N | Page text stored for citation |
| document → metrics | 1 : N | A filing evidences many figures |
| analysis → claims | 1 : N | One claim-analysis job extracts several claims |
| analysis → report | N : M | A report references 1–5 analyses via JSONB (not a join table — MVP pragmatism) |

---

## 5. Views (read models, no duplication of stored data)

| View | Definition (sketch) | Used by |
|---|---|---|
| `v_metric_pairs` | Self-join `financial_metrics` on `(symbol, metric_code, period_end, basis)` where one side is `as_filed` (primary/derived) and the other `vendor_standardised`; computes `difference`, `difference_pct` | E1, `/verification` |
| `v_latest_metric` | `DISTINCT ON (symbol, metric_code, period_end, basis, statement_type, variant)` ordered by `created_at DESC`, excluding `superseded_by IS NOT NULL` | E1 |
| `v_anomaly_summary` | `COUNT(*) GROUP BY symbol, test, classification` | `/anomalies`, dashboard |
| `v_coverage` | Per instrument: min/max date, bar count, dividend count | `/instruments`, `/system/status` |

These reproduce the logic in `results/reconciliation.csv` and `results/anomaly_crossref.csv`
without storing derived duplication.

---

## 6. Importing the existing research without modifying it

### 6.1 Principles

- The dataset directory is opened **read-only**. No file inside it is written, renamed or
  reformatted by any script.
- Every import is **idempotent** (`INSERT … ON CONFLICT DO UPDATE` on natural keys).
- Every import records `source_file` + `source_row` so a DB row can be traced back to a
  CSV line, exactly as the research does.
- The import refuses to proceed if the document manifest hash check fails.

### 6.2 CSV → table mapping

| Source | Target | Natural key |
|---|---|---|
| `results/daily_returns.csv` | `market_prices` (OHLCV only) | `(symbol, trade_date, 'raw')` |
| `results/risk_metrics.csv` | `analysis_results` (E3, seeded, `analysis_type='baseline_metrics'`) | `input_hash` |
| `results/fund_checks.csv` | `analysis_results` (E3) | `input_hash` |
| `results/anomaly_log.csv` + `anomaly_crossref.csv` | `anomalies` | `(symbol, trade_date, test)` |
| `results/event_study.csv` (+ daily) | `analysis_results` (E3, `event_study` output) | `input_hash` |
| `results/reconciliation.csv` | `financial_metrics` (both statements) | `(symbol, metric_code, period_end, basis, statement_type, variant)` |
| `results/data_quality.csv` | `analysis_results` (E1 data-quality flags) | `input_hash` |
| `doc/datasetA/nav/*.csv` | `fund_nav` | `(fund_id, nav_date)` |
| `doc/datasetA/corporate_actions/*.csv` | `corporate_actions` | `(symbol, action_type, ex_date)` |
| `doc/datasetB/quarterly_financials/*.csv` | `financial_metrics` where not already represented from `reconciliation.csv`; otherwise skipped to avoid duplicate vendor rows | same key |
| `doc/datasetB/documents/document_manifest.json` | `company_documents` | `sha256` |

**Important:** `reconciliation.csv` is the authoritative source for `as_filed` values —
it already carries `filed_document`, `filed_line_item`, `filed_location` and the derived
vs reference distinction. Re-parsing the PDFs at seed time to "re-extract" those numbers
would reintroduce the OCR error documented in audit L9 and would violate the
"do not recreate existing functionality" rule. PDF parsing is used **only** for page text
(`document_pages`) and the integrity check.

#### 6.2.1 Splitting a reconciliation row into two metric rows

Each of the 39 reconciliation rows holds a vendor value **and** a filed value. The seed
splits it into two `financial_metrics` rows sharing `(symbol, metric_code, period_end,
basis)` and differing in `statement_type` and `variant`:

| Reconciliation field | `vendor_standardised` row | `as_filed` row |
|---|---|---|
| `vendor_value` | `value` | — |
| `vendor_source_file`, `vendor_row`, `vendor_column` | `source_file`, `source_row`, `source_column` | — |
| `filed_value` | — | `value` |
| `filed_document` | — | resolve to `document_id` (+ `page` parsed from `filed_location`) |
| `filed_line_item` | — | `line_item` |
| `status` = `MATCH (PRIMARY)` | `verification_status='verified'`, `variant='primary'` | same |
| `status` = `DIFFERS (PRIMARY)` | `verification_status='differs'` | `variant='primary'` |
| `status` = `MATCH (DERIVED)` | — | `variant='derived'`, `verification_status='verified'` |
| `status` = `DIFFERENT BASIS (REFERENCE)` | — | `variant='reference'`, `verification_status='different_basis'` |
| `status` = `NOT VERIFIABLE` | `verification_status='not_verifiable'` | no filed row (no filed value in the collection) |

Rows whose `filed_value` is empty are skipped on the filed side rather than inserted as
NULL, keeping `UNIQUE` intact.

### 6.3 PDFs → `company_documents` + `document_pages`

1. Read `document_manifest.json`; verify all 21 SHA-256 hashes (abort on mismatch).
2. Insert one `company_documents` row per entry, mapping `doc_type` strings to the enum
   and `publication_date` to `date`.
3. Locally, open each PDF with PyMuPDF and extract per-page text into `document_pages`.
   For scanned documents (HDFC Bank), mark `extraction_status='ocr_required'` and record
   the note; do not trust the text layer for digits.
4. Compute `text_sha256` on the concatenated page text.
5. The PDFs stay on the developer machine.

### 6.4 As-filed hard-coded values

`scripts/evidence.py` contains the `FILED` table (41 tuples) with document names, page
locations and primary/derived/reference markers. The seed script imports this table
**by reading `results/reconciliation.csv`**, which is the persisted form of the same data,
and resolves `filed_document` filenames to `company_documents.id` via `sha256`/filename.
This keeps a single source of truth and avoids transcribing figures a second time.

### 6.5 Verification after import

A read-only post-check must confirm:

| Check | Expected |
|---|---|
| `market_prices` rows | 1,488 (247 × 6 series minus the dropped RELIANCE bar) |
| `fund_nav` rows | 741 (247 × 3) |
| `corporate_actions` rows | 9 |
| `company_documents` rows | 21, all hashes unique |
| `document_pages` total pages | equals the sum of manifest page counts |
| `anomalies` rows | 69 |
| `financial_metrics` as_filed primary rows | matches the primary rows in `reconciliation.csv` |
| E3 baseline metrics | equal to `risk_metrics.csv` within 1e-12 |

---

## 7. Indexing and performance for the MVP scale

Data volume is tiny (≈1,500 price rows, 69 anomalies, 39 reconciliation rows). Correctness
dominates performance, so indexing is deliberately minimal:

| Index | Reason |
|---|---|
| `market_prices (symbol, trade_date DESC)` | Every chart and metric query |
| `fund_nav (fund_id, nav_date DESC)` | NAV charts |
| `financial_metrics (symbol, metric_code, period_end, basis)` | E1 verification lookup |
| `analysis_results (session_id, created_at DESC)` | "My analyses" list |
| `analysis_results (status, created_at)` | Crash-recovery sweep |
| `anomalies (symbol, trade_date DESC)`, `(classification)` | Filtered anomaly table |
| `document_pages` GIN on `to_tsvector` | Future evidence search |

No partitioning, no materialised views, no read replicas — all unjustified at this size.

---

## 8. Retention and deletion

| Data | Retention | Mechanism |
|---|---|---|
| `uploaded_content` (bytes + text) | 30 days | `expires_at`; nightly `DELETE` in the API process or a Render cron job |
| `analysis_results` | 180 days | Sweep by `created_at` |
| `financial_claims` | Cascades with its analysis | `ON DELETE CASCADE` |
| `reports` | 90 days | `expires_at` |
| Seeded market/metrics/documents | Permanent (frozen research) | Never deleted by retention jobs |

Deleting an upload must not delete a report that cited it: reports store their own
`sources` snapshot, so provenance survives.

---

## 9. Normalisation notes and deliberate compromises

| Decision | Why it is not "more normalised" |
|---|---|
| `analysis_results.output` is JSONB, not 20 child tables | Engine outputs are versioned documents, read whole by the UI; normalising them would freeze the schema to one methodology version |
| `reports.analysis_refs` is JSONB, not a join table | 1–5 refs, never queried in reverse in the MVP |
| `financial_metrics.variant` is free text | The set (`primary`, `derived`, `reference`, `alternative_basis`) is small but may grow with new filings |
| `document_pages.text` stores full text | Needed for page-level evidence without deploying PDFs; ~few MB total |
| `data_quality` issues live inside `analysis_results` and `anomalies.data_quality_note` | Only 2 rows exist; a dedicated table would be overhead |
| `users` exists but is unused | Prevents a redesign when accounts arrive |

**Explicitly avoided:** entity–attribute–value schema for financials, separate tables per
quarter, per-provider tables (all sources are rows in `financial_metrics`/`market_prices`),
and soft-delete flags everywhere (retention is time-based, not state-based).

---

## 10. Open schema decisions

| # | Decision | Recommendation |
|---|---|---|
| SD1 | Whether to store the 21 PDFs as `bytea` too | **No.** Local-only; page text is sufficient for evidence. Revisit only if the UI needs a page image viewer |
| SD2 | Whether `financial_metrics` should include all 33 vendor columns | **No.** Only the 3 verified metrics + total income. Raw vendor CSVs stay in the dataset |
| SD3 | Whether `claim_corpus_items` ships empty | **Yes**, and `/system/status` reports E2 as `degraded`. Never seed with invented posts |
| SD4 | Whether analyses are cached by `input_hash` across sessions | **Recommended yes** for E3 (pure computation); **no** for E2/E1 when the input contains user content, to avoid cross-session leakage |
