# 01 — System Architecture

**Project:** Niveshaksh
**Version:** 1.0 (Phase 1 design)
**Date:** 29 November 2026
**Status:** approved design baseline for Phases 2–6
**Companion documents:** `00_DATA_AUDIT.md` · `02_API_CONTRACT.md` · `03_DATABASE_SCHEMA.md` · `04_ENGINE_DESIGN.md`

---

## A. Project overview

### A.1 Problem statement

An Indian retail investor encounters a financial claim — in a news article, a company
release, a WhatsApp forward, an influencer video or a social-media post — and cannot
readily answer: *is this number actually in the filing? is this return promise
realistic? what risk was involved? what am I not being told?*

The evidence needed to answer these questions exists, but it is fragmented across
company filings, exchange and AMFI publications, vendor data feeds and the claim itself.
Retail investors also lack the tools to separate **observed fact**, **computed
statistic** and **unverified assertion**.

Niveshaksh narrows that gap: it accepts a claim or a security, checks the claim against
primary filings, computes historical risk–return facts from real price data, flags
promotional language, and returns an evidence-backed explanation — without ever telling
the investor what to buy or sell.

### A.2 Objectives

| # | Objective | Success test (MVP) |
|---|---|---|
| O1 | Verify a financial figure against an original filing | Claim → SUPPORTED / CONTRADICTED / INCONCLUSIVE with document + page evidence |
| O2 | Expose promotional and misleading language | Annotated risk indicators with the exact triggering phrase |
| O3 | Compute risk–return facts deterministically | Metrics reproduce the research CSVs to the documented precision |
| O4 | Explain results in plain language | Report where every number is traceable and the LLM adds no new numbers |
| O5 | Keep provenance visible | Every figure carries source, retrieval date, verification status |
| O6 | Stay inside the educational boundary | No buy/sell/hold, no price target, no accusation of fraud |

### A.3 Target users

| User | Need | Design implication |
|---|---|---|
| Retail investor (primary) | "Is this claim true, and what risk am I taking?" | Plain-language report, three-part structure: Verified / Uncertain / Check yourself |
| Financially curious student | Learn how returns and risk are computed | Formulas and assumptions surfaced in the UI |
| Journalist / researcher | Trace a figure to a document | Page-level evidence links and CSV/JSON export |
| Evaluator / judge | See a working, honest system | Reproducible numbers, visible limitations, no invented data |

### A.4 The four engines

| Engine | Name | Single responsibility | Determinism |
|---|---|---|---|
| **E1** | Financial Information Credibility | Verify a financial figure against a filed value | Deterministic comparison; LLM may only *phrase* the result |
| **E2** | Financial Claim & Influencer Analysis | Extract claims and promotional risk indicators from text/screenshots/PDFs | Extraction may use an LLM; indicator rules are deterministic and auditable |
| **E3** | Risk–Return Intelligence | Compute returns, risk, anomalies and event studies | Fully deterministic Python; no LLM |
| **E4** | Investor Explanation | Compose a report from E1/E2/E3 outputs | LLM composes text under a strict numeric guard |

Detailed boundaries: `04_ENGINE_DESIGN.md`.

### A.5 MVP scope (frozen for 23 December 2026)

**In scope**
- 5 NSE stocks + NIFTY 50, 1-year window (2025-11-26 → 2026-11-26).
- 3 direct-growth mutual funds, same window.
- 21 company documents; Q1/Q2 FY27 reconciliation (39 rows) and 7 event studies.
- Claim verification for revenue, net income, basic EPS on consolidated/standalone basis.
- Text and PDF claim analysis; screenshot analysis with OCR.
- Report generation and download (HTML print-to-PDF).
- Public, unauthenticated read access; anonymous session ownership of analyses.

**Out of scope for MVP** (see §H)
- User accounts, saved portfolios, alerts, live prices.
- Any buy/sell recommendation, target price, or fraud determination.
- ML anomaly models, sector indices, NIFTY TRI.
- Non-result announcements corpus, complete event calendar.

---

## B. High-level architecture

```mermaid
flowchart TB
    subgraph Client["Browser — Vercel"]
        UI["Next.js App Router<br/>React · TS · Tailwind · Recharts"]
        SESSION["httpOnly session cookie<br/>anonymous client_session"]
    end

    subgraph API["FastAPI — Render"]
        ROUTES["API v1 routers"]
        VALID["Pydantic validation<br/>+ upload sanitisation"]
        ORCH["Analysis orchestrator<br/>status + polling"]
        E1["Engine 1<br/>credibility"]
        E2["Engine 2<br/>claim analysis"]
        E3["Engine 3<br/>risk-return"]
        E4["Engine 4<br/>report composer"]
        GUARD["Numeric guard<br/>+ citation guard"]
    end

    subgraph Data["Data layer"]
        PG[("PostgreSQL 16<br/>metrics · analyses · reports")]
        FILES[("Upload store<br/>Postgres bytea MVP")]
        LOCAL["Immutable research dataset<br/>local seed only"]
    end

    subgraph AI["AI services — server side only"]
        LLM["LLM API<br/>extraction + prose"]
        OCR["OCR path<br/>PyMuPDF text layer → vision fallback"]
    end

    UI -->|HTTPS JSON / multipart| ROUTES
    SESSION -.-> ROUTES
    ROUTES --> VALID --> ORCH
    ORCH --> E1 & E2 & E3
    E1 --> GUARD
    E2 --> GUARD
    E3 --> GUARD
    GUARD --> E4 --> GUARD
    E1 --> PG
    E2 --> FILES
    E2 --> OCR
    E2 --> LLM
    E4 --> LLM
    E3 --> PG
    PG --> E1 & E3
    LOCAL -->|one-way seed script| PG
    E4 --> PG
```

**Reading the diagram.** The browser never talks to the LLM, the OCR path, or
PostgreSQL. Every number displayed comes out of PostgreSQL or an Engine 3 calculation;
the LLM sits behind the orchestrator and its output passes through the numeric guard
before it is stored.

---

## C. Technology decisions

| Layer | Choice | Why | Responsibility | Alternatives rejected for MVP |
|---|---|---|---|---|
| Frontend framework | **Next.js (App Router) + React + TypeScript** | File-based routing, server components for fast first paint, one Vercel deploy, typed API client | Pages, charts, report rendering, polling UI | SvelteKit — smaller ecosystem for Recharts/date tooling; plain Vite SPA — no SSR, more config for deployment |
| Styling | **Tailwind CSS** | Utility classes keep a small team consistent without a design system; zero runtime CSS-in-JS | Layout, typography, responsive tables | MUI/Chakra — heavier bundle, opinionated look, slower to customise for dense financial tables |
| Charts | **Recharts** | Declarative React charts, SVG, adequate for line/area/bar/drawdown; explicitly in the required stack | Price line, TR index, drawdown, event-window AR bars | D3 directly — powerful but weeks of work; Chart.js — imperative wrapper, less idiomatic in React |
| Backend | **FastAPI** | Pydantic validation, OpenAPI docs generated from the same models the frontend uses, async I/O for LLM calls | REST API, orchestration, validation, auth boundary | Flask — no native async/validation; Django REST — too much ORM/admin surface for 32 days |
| Data processing | **pandas + NumPy**, SciPy only where justified | The research core is already pandas and reproduces byte-for-byte | Seeding, metric computation, anomaly screening | Polars — faster but would require rewriting proven code; no benefit at 1,488 rows |
| Database | **PostgreSQL 16** | Numeric precision, constraints, JSONB for evidence, one managed service on Render | System of record for prices, metrics, claims, analyses, reports | SQLite — no concurrent writes on Render, weaker types; MongoDB — loses relational provenance joins |
| DB access | **SQLAlchemy 2 + psycopg 3**, explicit SQL for analytics | Parameterised queries by default; raw SQL where the aggregation is clearer | Transactions, upserts, read models | Raw string SQL everywhere — injection risk; ORM-only — awkward for window functions |
| AI | **Provider-agnostic LLM HTTP client, server-side only** | Keys stay on the server; model can be swapped if quota or quality fails | Claim extraction, indicator explanation, report prose | Client-side LLM calls — leaks keys, unverifiable; local model — no GPU budget, weaker extraction |
| Documents | **PyMuPDF + OCR fallback** | PyMuPDF is fast and already required; OCR needed because HDFC Bank's PDF is a scan with a corrupted text layer (audit L9) | Page text, page images, page-number citations | pdfplumber — no OCR; pure cloud OCR — per-page cost and another key |
| Async work | **FastAPI BackgroundTasks + DB status rows (MVP)** | No extra infrastructure; analyses are seconds-long | Run E1–E4 jobs, persist status | Celery/Redis — correct at scale, but a second service to deploy and monitor inside 32 days |
| Deployment | **Vercel (FE) + Render (API + Postgres)** | Required by the brief; both have free tiers and Git-based deploys | Hosting, TLS, env management | Single VPS — manual TLS/ops; Cloud Run — more setup than the deadline allows |

### C.1 Decisions with explicit trade-offs

**D1 — Uploads stored in PostgreSQL (`bytea`), not object storage.**
Render's filesystem is ephemeral; a local `uploads/` folder would silently lose files on
redeploy. Object storage (S3/R2) is the correct long-term answer but adds a provider,
credentials and a signed-URL flow. With a 10 MB cap and one document per analysis, a
`bytea` column is operationally simpler and survives restarts.
*Trade-off:* row bloat and slower backups. Mitigation: retention job deletes uploads
after 30 days; migration to R2 is a Phase-7-or-later change, and the API contract already
returns opaque `upload_id`s so the storage backend can change without a client change.

**D2 — PDFs are not deployed; extraction happens at seed time.**
The 21 source PDFs are 78.5 MB and live outside Git. Shipping them to Render is
impractical. Instead the seed step extracts page text and page-level snippets locally and
stores them with the document hash; the UI links to the publisher URL recorded in
`document_manifest.json`.
*Trade-off:* the deployed app cannot re-extract a page; if a citation looks wrong, the
fix is a re-seed from the local dataset. Acceptable for a frozen research corpus.

**D3 — The research calculation core is vendored into the backend, not re-implemented.**
`risk_return.py` and `evidence.py` are copied verbatim into `backend/app/research_core/`
with a provenance header and the SHA-256 of the original file. Identical output is
asserted by a regression test against the nine result CSVs.
*Trade-off:* two copies of the logic. Mitigation: the copy is read-only-by-convention,
declared the single source of truth for the backend, and the test fails if output drifts.
Importing directly from the ignored dataset directory would break deployment.

**D4 — Analysis is asynchronous with polling, not synchronous.**
OCR plus two LLM calls can exceed a 30-second gateway timeout. `POST` returns `202` with
an `analysis_id`; the client polls `GET` every 1–2 s.
*Trade-off:* more frontend states. Mitigation: a shared `useAnalysis` hook with explicit
`queued/running/succeeded/failed` UI, designed once in Phase 2.

**D5 — No authentication in the MVP.**
The tool is public and educational; requiring accounts would add signup, password reset,
email and session management with no analytical benefit. Ownership is carried by an
httpOnly `client_session` cookie (a random UUID) plus unguessable UUID analysis IDs.
*Trade-off:* no cross-device history; a determined user can lose their session.
Mitigation: reports expose a shareable read-only link; the `users` table exists but is
unused until Phase 7+.

---

## D. Application modules

| Module | Route(s) | Responsibility | Engine(s) | MVP |
|---|---|---|---|---|
| **Dashboard** | `/` | Entry point: search an instrument, paste a claim, see the dataset's coverage window and limits | none (read) | Yes |
| **Stock analysis** | `/stocks/[symbol]` | Price + TR chart, metric cards, drawdown, anomaly table with classification, event-study windows | E3 | Yes |
| **Mutual-fund analysis** | `/funds/[code]` | NAV chart, fund return vs NIFTY price return, tracking error, beta, correlation, explicit "no TRI" caveat | E3 | Yes |
| **Financial verification** | `/verify` | Structured claim form; verdict card; side-by-side claimed vs filed value; page-level evidence | E1 | Yes |
| **AI claim analysis** | `/claims` | Paste text or upload screenshot/PDF; extracted claims; highlighted risk indicators; evidence status; missing disclosures | E2 → E1/E3 | Yes |
| **Investor report** | `/reports/[id]` | Composed report: summary, evidence, performance, risk, claim assessment, limitations, sources; print/download | E4 | Yes |
| Document viewer | `/documents/[id]` | Page image/text with the cited snippet highlighted | E1 | Stretch |
| Methodology | `/methodology` | Formulas, assumptions A1–A6/E1–E4, provenance tiers, limitation register | — | Yes (static) |

**Module boundary rule.** A page may call more than one endpoint but must not compute
financial metrics itself. Formatting (percent, ₹ crore, dates) is the only arithmetic
allowed in the frontend.

---

## E. Data flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Investor
    participant F as Next.js
    participant A as FastAPI
    participant D as PostgreSQL
    participant G as Engine
    participant L as LLM / OCR

    U->>F: Paste claim, upload PDF, or pick a stock
    F->>A: POST /api/v1/claims/analyze (text | file)
    A->>A: Validate type, size, magic bytes, sanitise
    A->>D: INSERT uploaded_content + analysis_results(status=queued)
    A-->>F: 202 analysis_id and poll_url
    F->>A: GET /api/v1/claims/{id}
    A->>L: Extract text (OCR) / claims (structured JSON)
    L-->>A: Claims + spans (untrusted content)
    A->>G: E2 rules + E1/E3 verification per numeric claim
    G->>D: Read filed metrics, price series
    G->>D: INSERT financial_claims, analysis_results(output)
    G->>L: Compose explanation from fixed facts
    L-->>A: Prose
    A->>A: Numeric + citation guard
    A->>D: UPDATE analysis_results(status=succeeded)
    F->>A: GET (poll) -> 200 result
    F->>U: Verdict, indicators, evidence, limits
    U->>F: Generate report
    F->>A: POST /api/v1/reports/generate
    A->>G: E4 assembles sections from stored results
    A->>D: INSERT reports
    F->>A: GET /api/v1/reports/{id}
    F->>U: Report + download
```

**Step-by-step contract**

1. **User input** — free text (≤ 20,000 chars), a screenshot/PDF (≤ 10 MB), or a symbol selection.
2. **Frontend** — validates early (type, size, required fields), shows the study window and disclaimer, sends no secrets.
3. **Backend API** — authenticates the *session* only (cookie), applies rate limits, assigns `request_id`.
4. **Validation** — Pydantic schema; MIME sniffing from magic bytes; filename sanitisation; text length caps; symbol must exist in `instruments`.
5. **Engine routing** — the endpoint fixes the engine. No client-supplied engine choice.
6. **Persistence** — raw input in `uploaded_content`; one `analysis_results` row per job; every extracted figure in `financial_claims`; every cited document in `company_documents`.
7. **Engine output** — a JSON document validated against the engine's response model, stored in `analysis_results.output` with `methodology_version`.
8. **Report** — E4 reads only stored engine outputs; the LLM composes prose; the numeric guard rejects any figure not in the input set.
9. **Display** — the frontend renders typed data, labels every section with its evidence status, and keeps the disclaimer visible.

---

## F. Security and reliability

| Concern | Control | Notes |
|---|---|---|
| **API key protection** | LLM/OCR keys exist only in Render environment variables; server-side calls only; `.env` git-ignored; `.env.example` holds blanks | Never `NEXT_PUBLIC_*`. Add a CI-less pre-commit secret scan in Phase 7 |
| **Upload validation** | Allow-list `application/pdf`, `image/png`, `image/jpeg`; verify magic bytes (`%PDF-`, `\x89PNG`, `\xFF\xD8\xFF`); reject on mismatch; strip filenames (store hash + generated name) | Extension alone is never trusted |
| **Size limits** | 10 MB hard cap (configurable `MAX_UPLOAD_MB`), enforced at ASGI level before parsing; page cap 40 for PDFs; image ≤ 4000 px per side | Prevents decompression bombs |
| **SQL injection** | SQLAlchemy Core/ORM with bound parameters; any raw SQL uses `text()` + bind params; no string interpolation of user input; read-only DB role for analytics queries | The seed script uses parameterised inserts |
| **Input sanitisation** | Pydantic types + ranges; symbols validated against `instruments`; text NFC-normalised, control chars stripped; extracted text stored as plain text and rendered escaped (never `dangerouslySetInnerHTML`); citations rendered from structured fields, not the model's string | Treat all extracted/model text as hostile |
| **Prompt injection** | Claim content is inserted inside delimited data blocks, never as instructions; the model has no tools, no DB access and no ability to call other endpoints; output must match a JSON schema; the numeric guard and citation guard run regardless of model output | A malicious post must not change the verdict logic |
| **Rate limiting** | Per-IP sliding window: 60 reads/min, 10 analyses/10 min, 3 report generations/10 min; per-session cap on stored analyses; `429` with `Retry-After` | slowapi or a small Postgres-backed limiter; no Redis in MVP |
| **Authentication boundaries** | Public read for seeded market data; anonymous session required to create/read own analyses; report IDs are UUIDv4 and unlisted (shareable by design, never enumerable); admin/seed endpoints disabled in production or protected by a server-only token | No endpoint accepts a `user_id` from the client |
| **Error handling** | Uniform error envelope; stable codes; no stack traces, SQL or provider messages to the client; `request_id` logged; engine failures set `status=failed` with a safe `user_message` and a technical `internal_code` | See `02_API_CONTRACT.md` §1.4 |
| **Financial provenance** | Every stored value carries `data_source_id`, `retrieval_date`, `verification_status`, and either `source_file`+`source_row` (vendor) or `document_id`+`page` (filing) | Enforced by NOT NULL constraints where the value is evidential |
| **Reliability of async jobs** | `analysis_results` rows older than 10 min in `running` are marked `failed` on next read (crash recovery); jobs are idempotent per input hash | BackgroundTasks can be lost on deploy — this makes the failure visible instead of hanging |
| **Retention / privacy** | Uploads and analysis text deleted after 30 days; reports after 90 days; no personal data requested | A user may paste personal content — short retention limits exposure |
| **Transport** | HTTPS only; HSTS; CORS allow-list (`BACKEND_CORS_ORIGINS`); cookies `Secure; HttpOnly; SameSite=Lax` | Vercel and Render provide TLS |
| **Dependency hygiene** | Pinned lockfiles; `pip-audit`/`npm audit` in Phase 7; no postinstall scripts from unknown packages | — |

### F.1 Honest limits of these controls

- Rate limiting by IP is bypassable; it stops accidents and casual scraping, not a
  determined attacker. Acceptable for a public educational MVP.
- The numeric guard catches invented numbers in prose; it cannot catch a *misleading but
  arithmetically valid* selection of a real number. Report structure therefore fixes which
  facts must appear.
- `bytea` uploads are not virus-scanned. PDFs are parsed by PyMuPDF in-process; a malicious
  PDF is a real risk. Mitigation: size/page caps, no JavaScript execution, no external
  link following, and files are never served back with `Content-Disposition: inline` for
  arbitrary types.

---

## G. Deployment architecture

```mermaid
flowchart LR
    subgraph GH["GitHub — user-controlled"]
        REPO["palaashika26-bot/niveshaksh"]
    end

    subgraph V["Vercel"]
        NEXT["Next.js<br/>SSR + static assets<br/>NEXT_PUBLIC_API_BASE_URL"]
    end

    subgraph R["Render"]
        API["FastAPI web service<br/>uvicorn · Python 3.12<br/>/health liveness"]
        PG[("Render PostgreSQL 16<br/>managed backups")]
    end

    subgraph EXT["Third parties"]
        LLM["LLM API"]
        PUB["Publisher sites<br/>evidence links"]
    end

    REPO -->|user pushes| V
    REPO -->|user pushes| R
    NEXT -->|HTTPS + credentials include| API
    API --> PG
    API --> LLM
    NEXT -.->|outbound links only| PUB
```

| Component | Platform | Configuration |
|---|---|---|
| Frontend | Vercel | Root directory `frontend/`; env `NEXT_PUBLIC_API_BASE_URL`; preview + production deploys; no secrets |
| Backend | Render Web Service | Root `backend/`; `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; health check `/health`; env from `.env.example` keys; Python 3.12 |
| Database | Render PostgreSQL (or Neon if Render quota is tight) | `DATABASE_URL` injected; SSL required; migrations run once via a release command |
| Seed | One-off Render job or local run against the remote DB | `backend/scripts/seed_research.py` reads the local dataset read-only; the 78.5 MB PDFs never leave the machine |
| CORS | Render env | Exact Vercel production domain (+ localhost in dev) |
| Observed risk | Render free tier spins down | First request after idle may take 30–60 s; the UI shows a "waking the engine" state; upgrade or a keep-alive ping before the demo |

**Deployment order:** Postgres → backend (health green) → seed → frontend (point at API) →
smoke test the four engines → freeze.

---

## H. MVP versus future scope

| Capability | MVP (by 23 Dec) | Future |
|---|---|---|
| Universe | 5 stocks, NIFTY 50, 3 funds, 1 year | NIFTY 100+, 5+ years, daily ingestion |
| Claims | Structured form + text/PDF/screenshot analysis | Batch URL ingestion, browser extension |
| Verification | Q1/Q2 FY27, 3 metrics, 5 companies | All quarters, all statement lines, automated filing ingestion |
| Risk | Vol, Sharpe, beta, MDD, VaR, anomalies, 7-event study | TRI, sector indices, robust/EWMA thresholds, pooled event studies |
| Reports | HTML + print-to-PDF, stored JSON | Branded PDF, share links with expiry, email |
| Auth | Anonymous session cookie | Accounts, saved watchlists, alerts |
| Storage | Postgres `bytea` | Object storage with signed URLs |
| Async | BackgroundTasks | Queue + workers |
| AI | One provider, JSON-schema outputs, numeric guard | Multi-provider fallback, evaluation harness |
| Ops | Health endpoint + structured logs | Metrics, tracing, error tracking |

**Out of scope permanently (product boundary):** personalised advice, price targets,
portfolio recommendations, any statement that a named person committed fraud.

---

## Assumptions and open decisions

| # | Item | State |
|---|---|---|
| AD1 | Claim corpus for E2 (no real data exists) | **Unresolved.** Proposed: 10–20 manually curated real public posts with URL, date, screenshot, preserved text. Not fabricated. Owner: user + agent, before Phase 5 |
| AD2 | OCR provider in deployment | **Unresolved.** Local Tesseract is free but needs a system package on Render; a vision-capable LLM is simpler but costs per page and is non-deterministic. Decision required in Phase 5; recommend vision fallback for images, PyMuPDF text for PDFs with a rendered-page check |
| AD3 | Report download format | **Recommended:** server-rendered HTML + browser print-to-PDF (no headless Chrome on Render free tier). Alternative: WeasyPrint (adds system libs) |
| AD4 | Historical `risk_free_rate` | Fixed 6.0% assumption displayed as an assumption (research A1). A T-bill series is future scope |
| AD5 | Whether `financial_metrics` stores vendor rows at all | **Recommended:** yes, with `statement_type='vendor_standardised'`, so contradictions remain visible; never blended with filed values |
| AD6 | Seed idempotency key | **Recommended:** `(source_file, source_row)` for CSV rows and `sha256` for documents |

No other architectural decisions are outstanding.
