# Niveshaksh API

## Local setup

Run these commands from `backend/` with Python 3.12 on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app
```

On macOS or Linux, use `python3.12` to create the virtual environment and `.venv/bin/python` for the last two commands.

The local launcher binds to `127.0.0.1` on `BACKEND_PORT` (default `8000`). Configuration is optional for Task 3.1. To override defaults, copy the repository root's `.env.example` to `.env` and edit the applicable entries. Process environment variables take precedence. `APP_NAME` sets the API documentation title and `LOG_LEVEL` controls application request logs.

`BACKEND_CORS_ORIGINS` accepts a comma-separated list of exact browser origins such as `http://localhost:3000,https://example.vercel.app`. Use scheme, host and optional port. If the setting is absent, `APP_ENV=development` allows the local frontend origin. Other environments require explicit origins. An empty setting disables cross-origin access.

For staging on Render, use the repository root as the build context with `backend/Dockerfile`. The image includes database migrations and local Tesseract. Configure `/health` as the health check and use the staging and frontend instructions in `docs/05_PHASE_6_INTEGRATION.md` at the repository root.

## Startup checks

In a second terminal, run these commands against the local server.

```powershell
curl.exe -i http://localhost:8000/health
curl.exe -i -X POST http://localhost:8000/health
curl.exe -i -X OPTIONS http://localhost:8000/health -H "Origin: http://localhost:3000" -H "Access-Control-Request-Method: GET"
```

- `GET /health` returns HTTP 200 and `{"status":"ok","service":"niveshaksh-api","version":"1.0.0"}`. The probe is independent of PostgreSQL and the AI provider.
- `POST /health` returns HTTP 405 with `error.code` equal to `METHOD_NOT_ALLOWED`. Its `error.request_id` matches the `X-Request-ID` header and the JSON request log.
- The preflight returns HTTP 200 and allows `http://localhost:3000` with credentials under the default development settings.

`/docs` serves interactive API documentation. The versioned router reserves `/api/v1` for the application endpoints described in `docs/02_API_CONTRACT.md` at the repository root.

## PostgreSQL migrations

Use PostgreSQL 16 and an empty development database. Set `DATABASE_URL` in the repository root's `.env` or the process environment. The migration role needs permission to create schema objects and install the `citext` extension if it is absent.

From `backend/` on Windows, run the following commands after installing the updated dependencies.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
```

Revision `0001_initial_schema` creates the schema, four views and seven tiered source catalogue entries. Revision `0002_llm_extraction_source` adds LLM extraction as an unverified T5 source. Revision `0003_report_job_started_at` records the report worker start time for stale-job recovery. Revision `0004_research_provenance` adds filing locators and AMFI snapshot fields and preserves the NAV and anomaly precision required by the archive. A repeated `upgrade head` uses Alembic's revision table to skip applied revisions. Review the SQL without a database connection with `python -m alembic upgrade head --sql` using the same virtual environment.

Use `psql -X -v ON_ERROR_STOP=1 -d niveshaksh_test -f ../db/tests/initial_schema.sql` to run the constraint checks against a disposable database named `niveshaksh_test`. The script rolls back its fixtures. `python -m alembic downgrade base` removes the application schema and its rows. It retains `citext` because the extension can be shared with other schemas.

The schema follows the SQLAlchemy Core approach. `app.database.create_database_engine` opens connections on demand and uses psycopg 3. Wrap related writes in `with engine.begin() as connection` so any exception rolls back the transaction. The health route can start independently of PostgreSQL.

`v_metric_pairs` compares equal-unit rows using `(vendor_value - filed_value) / filed_value` and returns a null ratio for a zero filed value. `v_coverage` counts raw bars and cash dividends.

## Anonymous sessions

The `client_session` cookie contains a signed UUID and expiration. Its default lifetime is 30 days from issue. `SESSION_MAX_AGE_SECONDS` overrides that lifetime for newly issued cookies. Set `SESSION_SIGNING_KEY` to a persistent random value of at least 32 bytes and share it across backend instances. For example, generate a key with `python -c "import secrets; print(secrets.token_hex(32))"` and store it in the server environment. Local development can use a temporary key. Restarting with a different key invalidates the old cookies.

The cookie is `HttpOnly`, host-only, and scoped to `/api/v1` with `SameSite=Lax`. It uses `Secure` outside local development. Use the same hostname for local frontend and backend URLs, such as `localhost` on ports 3000 and 8000. Production needs same-site HTTPS origins or a same-site proxy for credentialed API requests using these cookie settings. Cross-origin requests also use `credentials: "include"` and an allowed frontend origin.

Use `get_or_create_session` on the contract's first-call bootstrap path. It preserves a valid cookie and issues a new one for a missing, expired, or invalid cookie. Use `require_session` on paths that require an existing session and `require_owner` with the stored `session_id` to protect analysis reads and report inputs. An invalid or missing session returns `401 SESSION_REQUIRED`. A valid session accessing a resource it does not own returns `403 NOT_OWNER`. Report retrieval by unlisted UUID follows the sharing rule in the API contract.

## Jobs and polling

`app.jobs` persists analysis and report jobs in `analysis_results` and `reports` and moves them through `queued → running → succeeded | failed`. A route calls `create_job` inside the request transaction, returns HTTP 202 and schedules `run_job` as a BackgroundTask. `run_job` claims a queued job once, runs its work under a 120-second limit, validates the result columns and writes the result. Reports require a successful numeric guard. A `JobFailure(code, message)` raised by the work stores that contract error code. A late result stores `ANALYSIS_TIMEOUT`, including when the work catches cancellation. Invalid results and unexpected exceptions store `INTERNAL_ERROR` with only the exception type in `internal_detail` for analyses.

Poll with `read_job`. It checks ownership and the requested engine before returning the row while the job is queued, running or succeeded. A failed job raises its contract error, for example HTTP 504 `ANALYSIS_TIMEOUT`. An anonymous report read uses `session_id=None` for share-by-link access. A queued or running job that reaches 10 minutes is marked failed with `ANALYSIS_TIMEOUT` in a separate committed transaction. Running jobs use their start time. Queued jobs use their creation time. A worker that finishes later cannot overwrite the terminal state.

Repeated analysis submissions with the same canonical input, owner, engine, analysis type and methodology version reuse an active or succeeded job. A PostgreSQL transaction lock serializes matching submissions. Failed and stale jobs can be resubmitted. Claim retries that reuse a job also reuse its upload. A 202 response gives the poll URL, and the GET response gives the current state.

Run the job tests against a disposable database at `alembic upgrade head`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/niveshaksh_test"
.\.venv\Scripts\python.exe -m pytest tests
```

## MVP endpoints (Task 3.5)

`app/read_routes.py` serves the synchronous reads and `app/analysis_routes.py` serves the asynchronous analyses and reports. Every route validates its input and returns the contract's envelope. `app.sessions` enforces ownership. `app/engines.py` registers all four engines. E2 jobs return 202 and surface 502 `UPSTREAM_AI_FAILURE` on polling when OpenRouter is unconfigured or extraction fails.

| # | Method and path | Validation and ownership | Handler | Engine dependency |
|---|---|---|---|---|
| 1 | `GET /health` | none | done | none |
| 2 | `GET /api/v1/system/status` | 503 before the seed | done | reports engine states |
| 3 | `GET /api/v1/instruments` | `type`, `q`, paging | done | none (database) |
| 4 | `GET /api/v1/instruments/{symbol}` | 404 | done | none (database) |
| 5 | `GET /api/v1/market/{symbol}/history` | dates, `fields`, paging, 404 | done | E3 for `returns`, `tr_index`, `range` |
| 6 | `GET /api/v1/market/{symbol}/metrics` | dates, `risk_free_rate`, 404 | done | E3 |
| 7 | `GET /api/v1/funds` | none | done | none (database) |
| 8 | `GET /api/v1/funds/{fund_id}/nav` | dates, paging, 404 | done | none (database) |
| 9 | `GET /api/v1/funds/{fund_id}/metrics` | dates, 404 | done | E3 |
| 10 | `POST /api/v1/verification/analyze` | metric, unit, quarter, stock, session issued | done | E1 |
| 11 | `GET /api/v1/verification/{analysis_id}` | owner only | done | as #10 |
| 12 | `POST /api/v1/claims/analyze` | JSON or multipart, file checks, session issued | done | `analyze_claim` (E2, Phase 5) |
| 13 | `GET /api/v1/claims/{analysis_id}` | owner only | done | as #12 |
| 14 | `POST /api/v1/risk/analyze` | dates, at least 60 returns, `include`, session issued | done | E3 |
| 15 | `GET /api/v1/risk/{analysis_id}` | owner only | done | as #14 |
| 16 | `GET /api/v1/anomalies` | filters, dates, paging, 404 | done | none (database) |
| 17 | `POST /api/v1/reports/generate` | existing session, 1-5 owned, succeeded, unique refs | done | E4 |
| 18 | `GET /api/v1/reports/{report_id}` | unlisted report ID, 90-day expiry | JSON or `?format=html` | E4 |

API request limits are 60 reads per minute, 10 analysis submissions per 10 minutes and 3 report submissions per 10 minutes per client IP. HTTP 429 includes `Retry-After`. Counters are local to one API process. Shared limits across instances and a per-session storage cap remain open.

`docs/evidence/task_3_5_examples.md` records one request and response per group. `tests/test_routes.py` exercises every route over HTTP with synthetic fixture rows. Engine test doubles exercise the job and response paths. The read routes need the Phase 4 research seed for real data.

## Backend exit verification (Task 3.6)

Verified on 3 December 2026 at Alembic head `0003_report_job_started_at`.

| Check | Result |
|---|---|
| `python -m pytest -q tests` without `TEST_DATABASE_URL` | 3 passed, 0 failed, 29 database cases skipped |
| Database test bodies through in-memory PostgreSQL 16.4 | 29 passed, 0 failed (14 lifecycle and 15 ASGI API cases) |
| Alembic SQL and `db/tests/initial_schema.sql` | Fresh upgrade, constraints and transaction rollback, downgrade to base and re-upgrade passed |
| OpenAPI comparison with `frontend/src/types/api.ts` | 25 interfaces checked, with the differences recorded below |
| Backend compile and installed Python dependencies | `compileall` and `pip check` passed |
| Native PostgreSQL/psycopg test run | Pending a disposable PostgreSQL service. The embedded tests ran SQL through an adapter. |

The HTTP cases verify that an owner can poll a job, a different session gets `403 NOT_OWNER`, and missing, expired or tampered cookies get `401 SESSION_REQUIRED`. Reports support unlisted links. Report inputs require ownership, and a numeric guard failure blocks the report. The test client verified cookie attributes and CORS headers. Browser testing of the deployed origins remains pending.

OpenAPI documents response envelopes for all 18 endpoints. The comparison below records the Phase 3 handoff reviewed before Phase 4.

| Area | Backend behavior and frontend impact |
|---|---|
| Polling states | `ReportResponse` describes a completed report. Queued and running report polls have `generated_at: null` and omit sections, sources and limitations. The client needs to branch on `status` before reading completed data. |
| Failed jobs | A poll returns the error envelope with a non-2xx status. `DATA_UNAVAILABLE` can be 503 while a hook is pending. The status union in the frontend also includes `failed`. |
| E1 response | `input_hash` is a string from the API contract and has no field in `VerificationAnalysis`. The frontend can ignore it. |
| Request and error optionality | The backend supplies `error.details` and `error.request_id` on every error. JSON claim requests can omit `input_type` and may send a null `source_context`. The frontend types use the narrower request shape and can keep sending it. |
| Metric values | E1/E2 numeric values use numbers with explicit nulls where documented. Synchronous risk metrics use `{ value, unit }` with a nullable `value`. E3 job metrics use numbers or null directly. The shared types lack E3 and read-route payloads for future wiring. |

## Seed and run E1 and E3 (Phase 4)

Set `DATABASE_URL` to a local development database. From `backend/`, apply the migrations and run the seed against the original study ZIP or its extracted `Niveshaksh_dataset` directory.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_research ../../Niveshaksh_dataset_2026-11-27.zip
.\.venv\Scripts\python.exe -m app
```

The seed verifies the manifest hashes of all 21 documents before any inserts. It writes one transaction with stable keys for 6 instruments, 1,488 market bars, 9 corporate actions, 3 funds, 741 NAV points, 39 reconciliation entries and 69 flags. It stores page text for eligible PDFs, the HDFC Bank scan warning, and the Infosys HTML table locator. Three annual reports retain their partial dates as supplied and have null exact dates. The 26 November AMFI snapshot is stored separately from the MFAPI series and reported alongside the same-day value. Raw files and PDFs stay in the local research archive.

E1 uses the absolute research tolerances of ₹0.5 crore or ₹0.005 per share after normalizing units. A decisive result needs a filed value with an exact PDF page or HTML table and period locator. Vendor values and reference figures appear in `vendor_context` and `related_filings`. The backend stores the normalized verdict and its evidence with the job, and writes the original claim and verdict in `financial_claims` in the same transaction. E1 accepts a structured claim with supporting wording. Automatic extraction from free text belongs to Phase 5.

E3 uses the vendored calculation functions and PostgreSQL inputs. The adapter accepts a custom risk-free rate and event window and returns JSON null for undefined numeric values. Market metrics require 60 aligned daily returns. Fund metrics require 60 common dates. The anomaly endpoint shows the study's fixed flags, with the Reliance non-trading bar removed and the ICICI Bank volume retained and marked. The benchmark is the NIFTY 50 price index. Event windows report descriptive estimates around collected announcements, and out-of-coverage windows retain a reason instead of a CAR.

Run the archive regressions with `python -m pytest -q tests/test_research.py` using the backend virtual environment. The PostgreSQL integration suite in `tests/test_research_api.py` seeds twice and tests the HTTP routes. Set `TEST_DATABASE_URL` to a migrated disposable PostgreSQL database to run it. `NIVESHAKSH_DATASET` optionally overrides the archive path used by the tests.

Verification took place at revision `0004_research_provenance`. The archive regressions reproduced 6 market metric rows, 3 fund rows, 69 anomaly keys, 17 event summaries and 77 daily event rows. The offline projection checked the pre-insert seed counts and all three verdicts using the archived values. It used a PDF reader test double for page content and a database test double for queries. Live PDF extraction and the final seeded PostgreSQL API run remain unverified in this environment after automatic approval review detected external telemetry in the integration command.

## Investor reports and claim analysis (Phase 5)

E4 uses deterministic explanations from the completed results linked by the report owner. The worker rechecks each reference, engine, status and owner inside its database read. It keeps the approved API fields and stores the rendered facts, citations, limitations and a binding digest in the existing report row. The original analyses retain their own access and retention rules. Submitted claim text and upload contents are excluded from the shared report.

The report builder binds each sentence to fields from a particular analysis and checks the rendered numbers and evidence references before persisting it. It preserves missing values as unavailable. A historical return carries its period, dividend basis and price-index benchmark. A separate benchmark return appears only if the stored result supplies it. The filing citation includes the original URL, page when available, and source hash. A failed guard ends the job with `500 INTERNAL_ERROR`.

After a successful poll, open `render_url` to view the same content in print-ready HTML and use the browser's print dialog for PDF. Reports remain unlisted and shareable until their stored expiry. Rendered text is escaped and headers disable scripts, embedded frames and indexing.

Run `python -m pytest -q tests/test_investor_reports.py` from `backend/` with the virtual environment. These tests use archived TCS values to verify the filing and signed return, exercise numeric and citation rejection, check worker dependency validation and check JSON/HTML via the in-process API. The full seeded report test lives in `tests/test_research_api.py` and needs `TEST_DATABASE_URL` pointing to a migrated disposable PostgreSQL database.

E2 analyses user-supplied text, screenshots and PDFs. PyMuPDF uses selectable text where available, with Tesseract for scans and known unreliable PDF text layers. OpenRouter proposes exact source spans. The backend checks those spans and applies heuristics to the submitted text. Eligible numerical claims go to E1 or E3. Registration claims remain unverified when an authoritative registry is unavailable. Upload transcripts and analysis spans are saved in the same transaction as a successful job.

Set `LLM_API_KEY` and `LLM_MODEL` in the local `.env`, in `.env.staging` for Compose, or in the approved staging service. Public-corpus evaluation remains pending. The staging configuration and end-to-end smoke command are documented in `docs/05_PHASE_6_INTEGRATION.md`.

E4 implementation is in `app/investor_reports.py`, with wiring in `app/engines.py`, `app/analysis_routes.py` and `app/jobs.py`. Verification lives in `tests/test_investor_reports.py`, `tests/test_research_api.py` and `tests/test_routes.py`. The E4 changes use the existing `reports` schema and leave the frontend and research archive untouched.
