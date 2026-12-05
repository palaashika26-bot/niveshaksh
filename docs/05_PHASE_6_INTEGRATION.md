# Phase 6 integration and staging

The backend exposes all 18 MVP routes. The frontend calls those routes through a same-origin rewrite. See the frontend README for hosted setup. The main contract for client work is `/openapi.json` from the running backend, together with `02_API_CONTRACT.md`. The previous Phase 3 comparison is recorded in `backend/README.md`.

## Endpoint handoff

| Method and path | Client behavior to verify | Current status |
|---|---|---|
| `GET /health` | Treat the unwrapped `status`, `service` and `version` as process health. | Backend test covers the endpoint. |
| `GET /api/v1/system/status` | Show `ready` and `degraded`. Show a visible unavailable state before the seed. | Dashboard displays backend readiness and a retry action. |
| `GET /api/v1/instruments` | Bind `type`, `q`, `limit` and `offset`. Branch on `items` and `count`. | Market explorer loads the stock catalogue and filters it locally. |
| `GET /api/v1/instruments/{symbol}` | Encode the symbol as a path component. Handle null coverage and source fields. | Stock screen loads the live source information. |
| `GET /api/v1/market/{symbol}/history` | Prefer `fields=ohlcv,returns,tr_index,range`. Handle null first-day returns and separate raw prices from total-return values. | Stock screen displays the latest archived closes and index observations. |
| `GET /api/v1/market/{symbol}/metrics` | Format `{value, unit}`. A ratio such as `-0.1298` is displayed as `-12.98%` when the metric is a return. Preserve null and distinguish ratios such as Sharpe from returns. | Stock screen displays live metric values and limitations. |
| `GET /api/v1/funds` | Use string scheme codes and a nullable NAV window. | Market explorer loads the fund catalogue. |
| `GET /api/v1/funds/{fund_id}/nav` | Use dated NAV points and nullable provenance fields. Keep the AMFI same-day comparison separate from the history. | Fund screen displays the latest archived NAV observations. |
| `GET /api/v1/funds/{fund_id}/metrics` | Surface the price-index limitation and handle null values and insufficient common dates. | Fund screen displays live metric values and limitations. |
| `POST /api/v1/verification/analyze` | Use the structured claim form. Send credentials, accept 202 and follow `poll_url`. | Form submits validated inputs to the API. |
| `GET /api/v1/verification/{analysis_id}` | Show queued/running, then verdict and typed evidence. Show a table locator when `page` is null. Handle `401`, `403` and failed worker responses. | The form polls and displays the verdict and filing evidence. |
| `POST /api/v1/claims/analyze` | Send either JSON text or multipart file and let the browser set the multipart boundary. Show 413 and 415 in context. | The form sends JSON text or multipart uploads. Local staging uses Ollama. |
| `GET /api/v1/claims/{analysis_id}` | Treat missing extraction and numeric checks as unavailable. Display indicators without assigning guilt or regulatory status. Show 502 for provider or OCR failures. | The form displays claims, warnings and filing citations. |
| `POST /api/v1/risk/analyze` | Encode `from` and `to` as ISO dates. Show `422` for an insufficient window. | The risk form submits dates and polls the job. |
| `GET /api/v1/risk/{analysis_id}` | E3 job metrics are numbers or null directly. Preserve signs and the study period. | Risk results display signed returns and the historical window. |
| `GET /api/v1/anomalies` | Preserve the classification enum and use total filtered count for paging. Explain `unexplained` as a coverage limitation. | Risk and stock screens display live anomaly flags. |
| `POST /api/v1/reports/generate` | Submit 1–5 owned, completed references with matching engine IDs. Show unauthorized and invalid refs separately. | Report form submits analysis IDs using the current browser session. |
| `GET /api/v1/reports/{report_id}` | Branch before using completed report data. Pending `generated_at` is null. Open `render_url` for unlisted HTML and use the print dialog for PDF. | Report form polls, renders results and links to printable HTML. |

Verify frontend lint, typecheck and build with the locked dependencies before deployment. Failed polls return the standard error envelope. Shared poll handling should respect `Retry-After` on `429`, stop after 120 seconds and show a retry path. Browser requests that need the session use `credentials: "include"`.

## Local staging for API wiring

From the repo root, initialize `.env.staging` and bring up the Compose project. The API binds to loopback on port 8000. PostgreSQL uses a named volume, and the API starts after Alembic completes successfully. The initializer preserves an existing environment file and its session key.

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/init_staging.py
ollama pull qwen3:4b-instruct-2507-q4_K_M
.\backend\.venv\Scripts\python.exe backend/scripts/rebuild_staging.py
$studyZip = (Resolve-Path ../Niveshaksh_dataset_2026-11-27.zip).Path
docker compose --env-file .env.staging run --rm --no-deps --volume "${studyZip}:/research/study.zip:ro" api python -m scripts.seed_research /research/study.zip
curl.exe -fsS http://localhost:8000/api/v1/system/status
```

Use `http://localhost:8000` as the local API origin and `http://localhost:3000` as the frontend origin. Use the same hostname spelling for both. The staging initializer sets `LLM_PROVIDER=ollama` and `LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M`. Add those settings manually to an existing `.env.staging` before rebuilding. Keep the Ollama desktop app running. Docker Desktop reaches the host Ollama service through `host.docker.internal:11434`. A native FastAPI process uses `127.0.0.1:11434` by default.

To reproduce results on another computer, use the same project revision and dataset ZIP and pull the same Ollama tag. Compare the model ID from `ollama list` with `0edcdef34593`. Generate separate local credentials with the staging initializer on each machine. The E2 adapter sets the same seed and temperature on each machine. Compare the verified amount, verdict and evidence page. Model outputs can vary across runtime versions and hardware. If the first claim times out while the model loads, warm it with `ollama run qwen3:4b-instruct-2507-q4_K_M "Reply with OK."`, then retry.

Create a public test fixture and run the four-engine smoke test from the repo root.

```powershell
$fixture = Join-Path $env:TEMP 'niveshaksh-tcs-claim.txt'
Set-Content -LiteralPath $fixture -Encoding Ascii -Value 'TCS reported consolidated revenue of INR 73,188 crore in Q2 FY27.'
.\backend\.venv\Scripts\python.exe backend/scripts/smoke_phase6.py http://127.0.0.1:8000 --approved-e2-text $fixture
```

A successful live claim should report `SUPPORTED`, INR 73,188 crore, and the archived filing on page 8. Ollama staging runs on each developer's machine. A hosted API needs its own inference provider and cannot use a model on a developer's `localhost`.

Run the PostgreSQL-backed suite from a Windows PowerShell session that can reach the Docker Desktop engine. This command creates a disposable loopback database, applies migrations, runs the backend tests, then stops the test container. The suite uses a simulated OpenRouter response for its E2 integration test.

```powershell
.\backend\.venv\Scripts\python.exe backend/scripts/test_postgres.py
```

## Staging configuration

Render can build `backend/Dockerfile` with the repository root as the Docker build context. The image includes the Python application, migrations and local English/Hindi Tesseract language files. The context allowlist excludes secrets, the frontend and the immutable research inputs. Configure `/health` as the Render HTTP health path and use `/api/v1/system/status` to confirm database and seed readiness.

| Component | Staging configuration |
|---|---|
| Render backend | Docker runtime, root context `.`, Dockerfile `./backend/Dockerfile`, one worker, `APP_ENV=production`, `BACKEND_CORS_ORIGINS` set to the exact browser origin. Keep the API host on HTTPS. |
| PostgreSQL | PostgreSQL 16 staging database with a verified backup and recoverable connection details. Supply `DATABASE_URL` only to the backend and the operator running migrations or the seed. |
| Session signing | Set a persistent random `SESSION_SIGNING_KEY` of at least 32 bytes in the backend environment. Use the same key after restarts. |
| Vercel frontend | Root directory `frontend`. After API wiring, use a same-origin API base and rewrite `/api/v1/:path*` to the Render HTTPS backend. Verify forwarding of `Set-Cookie` and `Cookie`, and verify that private routes and reports bypass cache. |
| Engine 2 | Set server-side `LLM_API_KEY` and a pinned `LLM_MODEL`. `OCR_LANGUAGES=eng` is the default. Use `eng+hin` for Hindi inputs when both language files are installed. The public evaluation corpus remains pending. |

The session cookie is `Secure`, `HttpOnly` and `SameSite=Lax` in production. Prefer the verified same-origin Vercel rewrite for the default Vercel and Render domains. A custom HTTPS app and API subdomain on the same site is an alternative once both hosts are configured and tested. The frontend must resolve relative poll and render paths against its configured API origin. Confirm private responses keep `Cache-Control: private, no-store` through the chosen route.

The Tesseract adapter uses the PDF text layer first and renders pages that need local OCR. It retains page numbers and flags uncertain numeric tokens. The OpenRouter adapter accepts only exact text spans returned in a strict schema and requests restricted provider routing. Before enabling E2, choose an endpoint compatible with strict structured outputs and configure OpenRouter privacy or guardrails to exclude Safety Retention if zero data retention is required. Keep the API key in the server environment or the Render secrets panel.

For a hosted backend, `LLM_PROVIDER` defaults to `openrouter`. The staging test with `openrouter/free` authenticated successfully and returned HTTP 404 because no endpoint matched the zero-data-retention policy. Paid inference remains unapproved. The hosted demo can use the filing, risk, and reporting engines while live E2 is pending.

Documentation references [Render Docker](https://render.com/docs/docker), [Render health checks](https://render.com/docs/health-checks), [Render PostgreSQL backups](https://render.com/docs/postgresql-backups), [Vercel rewrites](https://vercel.com/docs/routing/rewrites), [OpenRouter routing policies](https://openrouter.ai/docs/guides/routing/provider-selection), and [Tesseract](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html).

## Approved staging sequence

1. Identify the actual Git checkout and record the backend and frontend release revisions. Build the Docker image from the repo root using `docker build -f backend/Dockerfile .`, check `tesseract --list-langs` in the image, and confirm the frontend builds from its lockfile.
2. Confirm the staging database and restore procedure. Take a recoverable backup before applying a schema change. Run `python -m alembic upgrade head` from `backend/`, then `python -m alembic current`. Head is `0004_research_provenance`.
3. Seed from the local archive with the documented `scripts.seed_research` command. Verify the seed count before opening the frontend. Run `python -m pytest -q tests` with a separate migrated `TEST_DATABASE_URL` pointing to a disposable database.
4. After deployment approval, check both origins and the same-origin API rewrite. Run `python -m scripts.smoke_phase6 <approved-api-origin>` from `backend/`. Save the run output privately because it contains unlisted report IDs. Add `--approved-e2-text <fixture>` once E2 is enabled. Exit `0` means all four smoke workflows passed, `2` means E1/E3/E4 passed with E2 pending, and `1` means a check failed.
5. In two fresh browser sessions, repeat the archive TCS claim and short-window risk error, the approved E2 numerical claim, and the TCS report. Open the original filing at page 8, confirm the negative return and the benchmark limitation, then print the report. Verify that the other session cannot poll the private analysis or submit it in a report, and can read the unlisted report link.
6. In an approved staging restart, verify successful jobs and reports are still retrievable. Confirm recovery of a stale job using the documented timeout workflow. If migrations or persistence fail, pause the rollout and use the agreed backup and restore process.

## Verification scope

- The endpoint table matches all 18 OpenAPI routes. On 4 December 2026, the full suite passed all 60 tests against disposable PostgreSQL in 39.64 seconds. This covers the TCS filing, risk metrics, report content and E2 claim persistence. E2 used a simulated OpenRouter response. The staging session test covers secure cookie attributes, an unchanged signing key across app instances, and the exact CORS origin. Pytest reported one Starlette `TestClient` deprecation warning. Live OpenRouter and Tesseract behavior remain unverified.
- The Next.js frontend uses a same-origin API rewrite configured by `BACKEND_API_ORIGIN`. The local browser smoke passed dashboard readiness, markets and instrument data, E1 filing evidence, E2 via Ollama, E3 signed returns, and printable E4 reports. Verify the rewrite and session cookie on the hosted domain before the demo.
- The Compose API ran locally with a healthy database and 39 seeded reconciliation rows. The host-side PostgreSQL rerun cleared all four earlier E1-related failures after E1 was changed to read `filed_location` from the base table. The complete four-engine smoke run is pending. This ZIP checkout has no Git metadata.
- E2 processing for user-supplied inputs is implemented. The Docker API completed the public TCS claim with Ollama 0.40.19 and returned `SUPPORTED`, INR 73,188 crore, and page 8 of the archived filing. Hosted E2 needs an eligible inference endpoint and a live smoke test. Corpus evaluation remains pending as agreed. Hosted deployment needs an approved target.
