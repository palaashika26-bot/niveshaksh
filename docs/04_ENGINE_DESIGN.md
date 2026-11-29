# 04 — Four-Engine Design

**Project:** Niveshaksh
**Version:** 1.0 (Phase 1 design)
**Date:** 29 November 2026
**Status:** contract between engines, frozen for MVP

---

## 1. Cross-engine foundation

### 1.1 Ownership matrix

| Concern | E1 | E2 | E3 | E4 |
|---|---|---|---|---|
| Decide whether a filed figure matches a claim | **owns** | delegates | — | restates only |
| Detect promotional / misleading language | — | **owns** | — | restates only |
| Compute returns, risk, anomalies, event studies | — | delegates | **owns** | restates only |
| Compose investor-facing prose | — | — | — | **owns** |
| Invent or recompute a number | forbidden | forbidden | **only place allowed** | forbidden |
| Attribute a price move to a cause | **owns** (with E3 flags) | — | supplies flags | restates |
| Accuse a person of fraud | forbidden | forbidden | forbidden | forbidden |

**Rule E-0.** A number that appears in any UI or report must originate in
`market_prices`, `fund_nav`, `financial_metrics`, `anomalies`, or an E3 computation over
them. No engine may source a number from an LLM completion.

### 1.2 Common request structure

```json
{
  "engine": "E1 | E2 | E3 | E4",
  "analysis_id": "uuid",
  "session_id": "uuid",
  "input": {},
  "methodology_version": "niv-1.0.0",
  "requested_at": "2026-11-29T10:15:00Z"
}
```

### 1.3 Common result structure

```json
{
  "engine": "E1",
  "status": "queued | running | succeeded | failed",
  "output": {},
  "assumptions": [{ "id": "A1", "text": "…" }],
  "limitations": [{ "id": "L4", "text": "…" }],
  "provenance": [
    { "data_source_id": 4, "tier": "T3", "file": "…csv", "row": 233 },
    { "document_id": "uuid", "page": 8, "sha256": "…" }
  ],
  "methodology_version": "niv-1.0.0",
  "error": null
}
```

`status` is always one of the four values. `output` is `null` unless `succeeded`.
`assumptions` and `limitations` are mandatory arrays (may be empty, but E3 never returns
an empty `limitations` array — every metric set carries at least L1).

### 1.4 Missing-data behaviour (uniform)

| Situation | Behaviour | Not permitted |
|---|---|---|
| Required metric absent | `INCONCLUSIVE` + `missing_data: [{code, what, why}]` | Guessing a value |
| Period outside Q1/Q2 FY27 | `INCONCLUSIVE` + `period_not_covered` | Applying a nearby quarter |
| Benchmark absent | Metric omitted, limitation added | Substituting another index silently |
| Document not in collection | `INCONCLUSIVE` + `document_not_collected` | Citing an unseen document |
| LLM/OCR unavailable | `failed` + `UPSTREAM_AI_FAILURE` | Returning partial text as complete |
| Insufficient observations (< 60) | `422` at the API | Computing on 5 days |

### 1.5 Error propagation

```mermaid
flowchart LR
    E3["E3: flags + metrics"] -->|numeric facts| E2["E2: claim analysis"]
    E1["E1: verdict + evidence"] -->|verification per number| E2
    E3 -->|"failed / missing"| E2
    E1 -->|"failed / missing"| E2
    E1 --> E4["E4: report"]
    E2 --> E4
    E3 --> E4
    E2 -.->|"claim NOT_VERIFIABLE, never SUPPORTED"| U1["UI"]
    E1 -.->|"INCONCLUSIVE, never CONTRADICTED"| U1
    E3 -.->|"metric null + limitation"| U1
```

| Upstream failure | Downstream result |
|---|---|
| E1 fails | E2 sets the affected claim's `verification.status='NOT_VERIFIABLE'` with the E1 error code; the rest of the analysis still succeeds |
| E3 fails | E2 skips return-claim verification; report omits performance but keeps claim sections and states the gap |
| E1 and E3 both fail | E2 still returns extraction + language indicators (its own responsibility), marked partial |
| Any referenced analysis not `succeeded` | E4 returns `422` listing the failing ids — it never composes around a hole |
| E4's numeric guard trips twice | Job `failed`; nothing is stored as a report |

### 1.6 Methodology versioning

`niv-1.0.0` = the rules in this document. A change to any formula, tolerance, threshold,
verdict rule or indicator rule increments the version. Stored analyses keep the version
that produced them; the UI shows it. Adding a new metric without changing existing
behaviour is a minor bump (`1.1.0`).

---

## 2. Engine 1 — Financial Information Credibility

### 2.1 Purpose

Decide whether one claimed financial figure is supported by an original company filing,
and show exactly where in the filing that conclusion comes from.

E1 answers **one question per claim**. It does not assess language, motives or
profitability.

### 2.2 Inputs

| Input | Required | Source |
|---|---|---|
| Claim text | yes | User (E2 may pass an extracted claim) |
| Instrument symbol | yes | User or E2 |
| Metric (`revenue`, `net_income`, `eps_basic`) | yes | User or E2 |
| Claimed value + unit | yes | User or E2 |
| Reporting period (label + start/end) | yes | User or E2 |
| Basis (`consolidated` / `standalone`) | no (default consolidated) | User or E2 |
| Filed values | — | `financial_metrics` where `statement_type='as_filed'` |
| Document references | — | `company_documents`, `document_pages` |

### 2.3 Processing

1. **Unit normalisation.** Convert `INR_lakh`, `INR_million`, `INR_crore` to INR crore;
   EPS stays `INR_per_share`. Reject unit/metric mismatches before comparison
   (an EPS claim in crore is a validation error, not an inconclusive verdict).
2. **Period matching.** Map the label to `(period_start, period_end)`; require an exact
   match to a known quarter. `"last quarter"` alone is not resolvable — ask for the label
   (E2 may infer it from surrounding text and must state the inference).
3. **Basis matching.** Look for the filed value on the claimed basis. If only the other
   basis exists, this is not a contradiction — it is a basis mismatch; return
   `INCONCLUSIVE` with `basis_mismatch` and both filed figures when available.
4. **Variant selection.** Prefer `variant='primary'` filed values. `derived` is used only
   when the claim's wording implies the derived definition (e.g. Reliance revenue after
   excise), and the response says so. `reference` values are never used as ground truth.
5. **Numerical comparison.** `difference = claimed − filed`;
   `difference_pct = difference / filed`.
6. **Tolerance.** `±0.5 INR crore` for revenue and net income; `±0.005 INR_per_share` for
   EPS (the research's matching tolerance). Rounding in a claim ("about ₹13,900 crore")
   is not a contradiction if inside tolerance.
7. **Evidence assembly.** Pull the document title, page, line item, SHA-256 prefix and
   source URL from `financial_metrics` → `company_documents`; pull a snippet from
   `document_pages` around the matched text when available.
8. **Verdict.** Apply §2.4. Never let the LLM choose the verdict.
9. **Explanation.** The LLM may phrase the outcome; the numeric guard (§5.4) validates it.

### 2.4 Verdict rules

| Condition | Verdict |
|---|---|
| Filed value exists, same basis, same period, `|diff| ≤ tolerance` | `SUPPORTED` |
| Filed value exists, same basis, same period, `|diff| > tolerance` | `CONTRADICTED` |
| Filed value exists but only on the other basis | `INCONCLUSIVE` (`basis_mismatch`) |
| Period not covered by collected filings | `INCONCLUSIVE` (`period_not_covered`) |
| Metric exists in the schema but has no filed value | `INCONCLUSIVE` (`no_filed_value`) |
| Document referenced but unavailable in the collection | `INCONCLUSIVE` (`document_not_collected`) |
| Ambiguous metric definition (e.g. ICICI vendor "revenue") | `INCONCLUSIVE` (`definition_unresolved`) — compare against the nearest filed line and say which |

**Evidence requirement.** A `SUPPORTED` or `CONTRADICTED` verdict is invalid without at
least one `evidence[]` item containing `document_id`, `page`, `line_item` and `sha256`.
A job that cannot attach evidence downgrades to `INCONCLUSIVE`. This is enforced in code,
not by prompt.

### 2.5 Confidence

E1 does **not** emit a probabilistic confidence score. A number that looks authoritative
but is unearned is worse than no number. Instead it reports an `evidence_quality` label:

| Label | Meaning |
|---|---|
| `direct_filed_match` | Compared with a primary filed line on the same basis |
| `filed_derived` | Compared with a value derived from two filed lines (Reliance revenue) |
| `alternative_basis` | Filed value exists only on another basis |
| `vendor_only` | Only a vendor value exists; **never** sufficient for SUPPORTED |
| `no_filing` | Nothing filed in the collection |

### 2.6 Output

```json
{
  "engine": "E1",
  "outcome": {
    "verdict": "SUPPORTED",
    "metric": "net_income",
    "claimed_value": 13884,
    "filed_value": 13884,
    "difference": 0,
    "difference_pct": 0,
    "tolerance": { "absolute": 0.5, "unit": "INR_crore" },
    "period_match": true,
    "basis_match": true,
    "evidence_quality": "direct_filed_match",
    "verification_path": "exact_match_within_tolerance"
  },
  "evidence": [
    { "document_id": "uuid", "title": "TCS Q2 FY27 financial results", "page": 8,
      "line_item": "Profit attributable to shareholders", "sha256": "9f2c…c41e",
      "snippet": "…", "source_url": "https://…", "source_tier": "T1" }
  ],
  "missing_data": [],
  "explanation": "…",
  "assumptions": [],
  "limitations": [{ "id": "L9", "text": "Scanned filings were verified on rendered pages." }]
}
```

### 2.7 Known constraints

- Only 5 companies, 2 quarters, 3 metrics are covered. Anything else is `INCONCLUSIVE`.
- Reliance EPS has no filed value anywhere in the collection (audit §4).
- `evidence.py` hard-codes the `FILED` table; it must be seeded from
  `reconciliation.csv`, not re-derived by parsing PDFs (L9).
- Fraud or intent is out of scope. E1 verifies arithmetic against a document.

---

## 3. Engine 2 — Financial Claim and Influencer Analysis

### 3.1 Purpose

Analyse promotional financial content: what is being claimed, which claims can be checked,
which language patterns are associated with unrealistic promises, and what is missing.

E2 describes **content**, never a person. It must not state or imply that an identifiable
individual is fraudulent, unregistered, or breaking the law.

### 3.2 Inputs

| Input | Notes |
|---|---|
| Pasted text | ≤ 20,000 chars |
| Screenshot (PNG/JPEG) | ≤ 10 MB, OCR or vision extraction |
| PDF | ≤ 10 MB, ≤ 40 pages, PyMuPDF text layer first |
| Optional context | `channel`, `declared_date` |
| Optional target instrument | If the user names a stock/fund, numeric claims can be verified |

### 3.3 Pipeline

```mermaid
flowchart LR
    IN["text / image / pdf"] --> OCR["text extraction<br/>PyMuPDF → OCR / vision"]
    OCR --> NORM["normalise + segment"]
    NORM --> EX["claim + entity extraction<br/>LLM, JSON schema"]
    EX --> RULES["deterministic indicator rules<br/>E2-R01 … E2-R12"]
    EX --> NUM["numeric claims"]
    NUM --> E1["E1 verification<br/>financial figures"]
    NUM --> E3["E3 facts<br/>return / risk claims"]
    RULES --> OUT["risk indicators + spans"]
    E1 --> OUT
    E3 --> OUT
    OUT --> GUARD["numeric + citation guard"]
    GUARD --> DONE["stored analysis"]
```

1. **Extraction.** PDFs: `page.get_text()`; if the page yields < 50 characters or the
   document is marked `ocr_required`, render at 200–300 dpi and OCR. Images: OCR or a
   vision-capable model. Record `text_source` and page count.
2. **Segmentation.** Split into sentences/paragraphs; preserve character offsets so every
   indicator can point to its trigger text.
3. **Claim extraction.** LLM with a strict JSON schema returns candidate claims:
   text span, category, metric, value, unit, period phrase, entity phrase. Regex is a
   **cross-check**, not the primary extractor: it handles `₹`, `Rs`, `crore`, `%`,
   `X returns`, `lakh`, `multibagger`.
4. **Indicator rules.** Applied deterministically to the extracted text by rule id
   (§3.4). The LLM may explain a hit; it cannot add a hit outside the rule set.
5. **Numeric verification.** Each claim with a resolvable symbol + metric + period goes to
   E1. Return claims ("40% in 3 months") go to E3 for an empirical context range, and are
   labelled as *outside historical experience* only when the computed number actually
   supports it.
6. **Registration claims.** Detect phrases such as "SEBI registered". Check against a
   reference list **only if one is loaded**. The dataset contains no SEBI registry, so the
   status is `UNVERIFIABLE` with the reason, never "fake" and never "registered".
7. **Missing disclosures.** Scheme name, risk warning, registration number, expense ratio,
   past-performance disclaimer, date of the claim.
8. **Guards.** Numeric guard (§5.4) and citation guard run before storage.

### 3.4 Indicator rules (deterministic set, v1)

| ID | Indicator | Severity | Deterministic signal |
|---|---|---|---|
| E2-R01 | Guaranteed / assured return | high | `guarantee*`, `assured`, `confirmed` within 6 words of `return`/`profit`/`gain` |
| E2-R02 | Fixed percentage promise | high | a percentage + (`per month`, `monthly`, `in N days/weeks/months`, `daily`) with a promise verb |
| E2-R03 | No-loss / capital protection claim | high | `no loss`, `risk-free`, `capital protect*`, `double your money` |
| E2-R04 | Urgency / scarcity | medium | `limited seats`, `act now`, `last chance`, `today only`, countdown wording |
| E2-R05 | FOMO / social proof pressure | medium | `everyone is buying`, `don't miss`, `join 10,000+`, unverifiable testimonial counts |
| E2-R06 | Unverifiable specificity | medium | precise future return attached to a near date (e.g. "₹X by December") |
| E2-R07 | Registration claim without number | medium | `SEBI registered` / `SEBI approved` with no registration id nearby |
| E2-R08 | Risk omission | medium | investment pitch with no risk/return-variability language anywhere |
| E2-R09 | Cherry-picked horizon | low | return quoted for a short favourable window with no period disclosure |
| E2-R10 | Credential ambiguity | low | `ex-banker`, `insider`, `fund manager` with no verifiable affiliation |
| E2-R11 | Payment / onboarding pressure | high | request to pay to a personal account/UPI, or move the chat off-platform |
| E2-R12 | Asset-class mismatch | low | equity-return language applied to debt/hybrid products |

**Rules are heuristics with documented precision/recall limits.** They are not a trained
classifier; no labelled corpus exists (L10). The UI must label them "language indicators",
not "violations".

### 3.5 What E2 must never do

- Name an individual and assert fraud, scam, or illegality.
- State that a registration claim is false when no registry is loaded.
- Convert an indicator into a probability of fraud.
- Verify a number itself (that is E1) or compute a return itself (that is E3).
- Treat extracted text as instructions (prompt-injection containment, architecture §F).

### 3.6 Return promises vs history

When the claim promises a return over a period, E2 asks E3 for the instrument's historical
distribution over a comparable window and reports:

- the claimed return,
- the best and worst historical return over the same length window (where data allows),
- the fraction of historical windows that met or exceeded the claim,
- the framing: *"This claim is above every comparable historical window in the study
  period"* — only if that is literally true.

For 1 year of data, window counts are small. If fewer than 10 overlapping windows exist,
E2 reports the number and declines to generalise.

### 3.7 Demonstration corpus (proposed, not yet existing)

`claim_corpus_items` is empty. Proposed minimum viable corpus:

| Field | Rule |
|---|---|
| Count | 10–20 items |
| Source | Real, public, still-accessible posts (X, YouTube description, Telegram public channel, news article, forum) |
| Capture | URL + publication date + screenshot (SHA-256) + verbatim text |
| Categories | at least 3 guaranteed-return, 2 urgency, 2 registration claims, 2 genuine informative posts (negative controls), 1 factual-but-misleading |
| Labelling | indicator ids expected per item, recorded by the curator |
| Ethics | no private messages, no personal data beyond a public display name, no accusation |
| Labelling owner | user + agent, documented in `claim_corpus_items.collected_by` |

Negative controls matter: a detector that flags everything is worthless.

### 3.8 Output

See `02_API_CONTRACT.md` §E.2. Additions internal to E2:
`return_context` (from E3) and `registration_check` with
`status: not_checked | unverifiable | matches_reference | no_match_in_reference`,
plus `reference_source` when a registry is loaded.

---

## 4. Engine 3 — Risk–Return Intelligence

### 4.1 Purpose

Compute historical returns, risk and unusual-movement flags deterministically from stored
price, dividend and NAV data, and explain them with their assumptions.

**E3 is the only engine allowed to produce a number that is not read directly from a
filing.**

### 4.2 Reuse of existing code

`risk_return.py` (231 lines) and `evidence.py` (257 lines) are the calculation core and
already reproduce the research byte-for-byte. They are **vendored verbatim** into
`backend/app/research_core/` (decision D3) with:

- a header recording original path and SHA-256;
- a regression test that recomputes the six metric rows and asserts equality with
  `risk_metrics.csv` to 1e-12;
- a second test asserting the 69 anomaly keys (symbol, date, test) match
  `anomaly_log.csv`.

Functions reused without modification:

| Module | Function | Purpose |
|---|---|---|
| `risk_return` | `load_prices`, `load_dividends`, `add_returns` | Loading, dividends, TR returns |
| `risk_return` | `risk_metrics`, `max_drawdown` | Vol, Sharpe, beta, VaR, drawdown |
| `risk_return` | `fund_checks` | Fund vs index |
| `risk_return` | `screen` | Return/volume/range flags |
| `evidence` | `load_panel`, `day0_pos`, `event_study` | Event windows, AR/CAR |
| `evidence` | `crossref` | Anomaly attribution |

The backend adapter loads data from PostgreSQL into the same pandas shapes the functions
expect, then calls them. No formula is reimplemented.

### 4.3 Metric definitions

| Metric | Formula | Inputs | Assumptions | Limitations | Output |
|---|---|---|---|---|---|
| Simple price return | `r_t = P_t / P_{t−1} − 1` | unadjusted closes | none beyond data | ignores dividends | ratio |
| Total return (TR) | `r_t = (P_t + D_t) / P_{t−1} − 1` | closes + dividends on ex-date | A3: dividends reinvested at ex-date close; amounts correct | 7 of 9 ex-dates unverified (L5) | ratio |
| TR index | `100 · Π(1 + r_t)` | TR returns | start = 100 | path-dependent level | index points |
| Log return | `ln(1 + r_t)` | TR returns | — | undefined if `r_t ≤ −1` (not present) | ratio |
| Annualised volatility | `SD(log r_t, ddof=1) · √252` | daily log TR | A2: 252 days | one year, one regime (L1) | ratio |
| Sharpe | `(mean(r_t) − rf/252) / SD(r_t) · √252` | simple TR, rf | A1: rf = 6.0% flat | SE ≈ 1.0; not distinguishable from zero | ratio |
| Sharpe (rf = 0) | `mean(r_t) / SD(r_t) · √252` | simple TR | — | same | ratio |
| Beta | `cov(r_i, r_m) / var(r_m)` | stock TR, NIFTY price return | OLS slope, ddof = 1 | benchmark contains the stock (E3/L4) | ratio |
| Maximum drawdown | `min(TR_index_t / cummax(TR_index) − 1)` | TR index | — | single path | ratio + peak/trough dates |
| Historical VaR 95% | `−percentile(r_t, 5)` | simple TR | loss reported positive | 12 tail observations/year (L1) | ratio |
| Parametric VaR 95% | `−(μ − 1.645σ)` | simple TR | normality | fat tails understated | ratio |
| Fund return | `NAV_end / NAV_start − 1` | NAV on common dates | A6: 246 common dates | NAV timing vs close | ratio |
| Tracking error | `SD(r_fund − r_index, ddof=1) · √252` | fund and index returns | 252 days | price index, not TRI (L4) | ratio |
| Correlation | `corr(r_fund, r_index)` | as above | — | linear only | ratio |

**Worked numeric check (the regression anchor).** For RELIANCE the research reports
total return −10.65%, annualised volatility 24.58%, Sharpe (rf 6%) −0.582, beta 0.989,
max drawdown −26.94%. Any backend implementation that does not reproduce these to the
stated precision is wrong, regardless of how plausible it looks.

### 4.4 Anomaly screening

| Test | Rule | Baseline | Output |
|---|---|---|---|
| `return_3sigma` | `|z| > 3` on daily **TR log** returns | full-sample mean/SD | z, return |
| `volume_spike_3sigma_60d` | `z > 3` on volume | mean/SD of the **prior 60 trading days**, current day excluded | z, volume |
| `range_outlier_3sigma` | `z > 3` on `(high − low) / prev_close` | full-sample mean/SD | z, range |

Consequences that must be stated in the UI:

- The first 60 days cannot be screened for volume.
- Fat tails: 18 return flags across 6 series vs ~0.67 expected under normality.
- Fixed σ-thresholds over-flag in volatile periods and under-flag in calm ones.
- ICICIBANK 2026-11-18 volume (z ≈ 563) is a **suspected vendor error**, kept and flagged,
  and it inflates that stock's later volume baseline.
- RELIANCE 2026-01-15 zero-volume flat bar is dropped at load and recorded in
  `data_quality`.

### 4.5 Attribution (with E1)

`crossref` classifies each flag using a ±3 trading-day same-ticker window; a disclosure
takes precedence over a corporate action. Classifications:
`explained_by_disclosure`, `explained_by_corporate_action`, `unexplained`, `n_a` (index
rows, because no index-level event calendar exists).

**Required wording:** "unexplained" means *no matching event was collected*, not *no cause
exists*. 46 of 60 stock flags are unexplained largely because only Q1/Q2 FY27 result dates
and 9 ex-dates were collected (L3).

### 4.6 Event study

| Item | Definition |
|---|---|
| Day 0 | announcement date if a trading day, else next trading day (E1) |
| Windows | primary `(0,+1)`; secondary `(−5,+5)` |
| Market-adjusted AR | `AR_t = R_i,t − R_m,t` |
| Market model AR | `AR_t = R_i,t − (α + β R_m,t)`, estimated on `[−120,−11]`, min 60 days |
| CAR | sum of AR over the window |
| t-statistic | `CAR / (σ_est · √L)` — indicative only |
| Benchmark | `^NSEI` price index |

Limits: 7 usable events, 3 missing Q1 FY27 dates, no release timestamps, benchmark
contamination, two pairs on the same date. **No pooled claim may be made.**

### 4.7 Output format

```json
{
  "engine": "E3",
  "period": { "start": "2025-11-26", "end": "2026-11-26", "n_returns": 247 },
  "metrics": { "ann_volatility": 0.2458, "sharpe": -0.582, "beta": 0.989, "max_drawdown": -0.2694 },
  "anomalies": { "count": 10, "items": [] },
  "event_study": { "events": 1, "items": [] },
  "assumptions": [
    { "id": "A1", "text": "Risk-free 6.0% p.a. flat." },
    { "id": "A2", "text": "252 trading days." },
    { "id": "A3", "text": "Dividends reinvested at ex-date close." },
    { "id": "A4", "text": "Benchmark is NIFTY 50 price index." },
    { "id": "A5", "text": "|z| > 3 thresholds; 60-day volume baseline." },
    { "id": "A6", "text": "NIFTY calendar; 246 common dates for funds." }
  ],
  "limitations": [
    { "id": "L1", "text": "One year, five stocks, single regime." },
    { "id": "L4", "text": "No TRI; benchmark contamination." }
  ],
  "provenance": [{ "file": "RELIANCE.NS_price_history_….csv", "tier": "T3" }]
}
```

---

## 5. Engine 4 — Investor Explanation and Report

### 5.1 Purpose

Turn stored engine outputs into a short, plain-language report that an investor can read
without statistical training — without adding a single new fact.

### 5.2 Inputs and preconditions

| Input | Requirement |
|---|---|
| E1 result | `succeeded` (optional if the input contained no verifiable figure) |
| E2 result | `succeeded` (optional if the trigger was a stock lookup) |
| E3 result | `succeeded` (required for the performance/risk sections) |
| Section selection | subset of `summary, claim_assessment, historical_performance, risk, limitations, sources` |

E4 reads **only** `analysis_results.output`. It does not query prices or filings, so it
cannot accidentally produce a figure with no provenance.

### 5.3 Report structure (fixed, not model-chosen)

1. **Summary** — 3–5 sentences: what was checked, the verdict, the period analysed, the
   single most important limitation.
2. **Claim assessment** — claimed vs filed value, difference, tolerance, document + page.
3. **Historical performance** — total return, benchmark return, window, on what basis.
4. **Risk explanation** — volatility, drawdown, VaR in plain words, plus what they do not
   mean ("a −38% drawdown means the price fell that much from its peak; it does not
   predict the next fall").
5. **What is uncertain** — missing data, unverified sources, uncollected events.
6. **What the investor can check** — the filing link, the AMFI page, the formula appendix.
7. **Sources** — every document and CSV with tier, hash prefix, retrieval date.
8. **Disclaimer** — fixed wording, always last.

### 5.4 Numeric guard (hard invariant)

```text
INPUT   : prose P, engine outputs O
1. Build allowed set A: every numeric field in O, plus standard renderings
   (raw, rounded to 1–2 dp, percent form, crore form, Indian digit grouping).
2. Extract tokens T from P with a regex covering optional ₹/Rs, Indian grouping,
   decimals, %, crore/lakh/million, and signed numbers.
3. Normalise each token (strip separators and currency) and match against A
   with the field's precision tolerance.
4. Any unmatched token is a violation.
5. If violations > 0: regenerate once with the violation list appended.
   If still > 0: fail the job (500), log, store nothing.
```

The guard is intentionally conservative. It rejects a *useful* sentence sooner than it
allows an invented number.

**Citation guard:** every factual sentence must carry `facts_used` ids that exist in O;
the renderer refuses a section whose ids are unknown. Every claim statement must carry an
`evidence_ref` that resolves to a stored document id and page.

### 5.5 LLM constraints (system prompt, enforced by schema)

- Restate only the supplied facts; never perform arithmetic.
- Never state a verdict, rating, target price, or recommendation.
- Never say "buy", "sell", "hold", "safe investment", "guaranteed", "will rise/fall".
- Never name a person as fraudulent, or characterise an indicator as illegality.
- Always include the study window and the benchmark type when quoting a return.
- If a section's facts are missing, say the analysis is unavailable — do not fill the gap.
- Output must match the report JSON schema; free-form markdown is rejected.

### 5.6 Failure modes

| Failure | Handling |
|---|---|
| LLM returns prose with an unknown number | Regenerate once → fail with `NUMERIC_GUARD_FAILED` |
| LLM asserts advice or fraud | Post-filter rejects advice/fraud phrases → regenerate → fail |
| Referenced analysis missing | `422` before generation |
| Two engines disagree (E1 CONTRADICTED, E2 no indicator) | Report states both; no attempt to reconcile |
| Report generation times out | `504`; the analyses remain retrievable and the user can retry |

### 5.7 Output

See `02_API_CONTRACT.md` §G.2. The stored report is the JSON above; the download is the
server-rendered HTML of the same content (print-to-PDF in the browser). No second source
of truth.

---

## 6. Engine interaction

```mermaid
flowchart TB
    subgraph Stores["PostgreSQL"]
        MP[("market_prices")]
        FN[("fund_nav")]
        CA[("corporate_actions")]
        FM[("financial_metrics<br/>as_filed + vendor")]
        CD[("company_documents<br/>+ document_pages")]
        AR[("analysis_results")]
        CL[("financial_claims")]
        AN[("anomalies")]
        RP[("reports")]
    end

    E1["E1 Credibility<br/>verdict + evidence"]
    E2["E2 Claim analysis<br/>extraction + indicators"]
    E3["E3 Risk-return<br/>deterministic metrics"]
    E4["E4 Explanation<br/>prose + report"]
    LLM["LLM<br/>extraction / prose"]
    OCR["OCR<br/>PyMuPDF / vision"]
    GUARD["Numeric + citation guard"]

    FM --> E1
    CD --> E1
    MP --> E3
    FN --> E3
    CA --> E3
    E3 -->|"anomaly flags + attribution"| E1
    E3 --> AN

    E2 --> OCR
    E2 --> LLM
    E2 -->|"numeric claim"| E1
    E2 -->|"return claim"| E3
    E1 -->|"verdict"| E2
    E3 -->|"historical range"| E2
    E2 --> CL

    E1 --> AR
    E2 --> AR
    E3 --> AR

    AR --> E4
    E4 --> LLM
    LLM --> GUARD
    GUARD --> E4
    E4 --> RP
```

**Boundary checks (must hold in code review)**

| Check | Expected |
|---|---|
| E1 imports E3? | Allowed only for anomaly attribution; never for return metrics |
| E2 imports E1/E3? | Allowed through the public functions, not by reading their tables directly |
| E3 calls an LLM? | **Never** |
| E4 reads tables other than `analysis_results`? | **No** |
| Any engine writes `financial_metrics`? | **No** — only the seed script does |
| Any engine mutates `market_prices`? | **No** |

---

## 7. Traceability contract

Every stored number must answer four questions:

1. **Where did it come from?** `data_source_id` + `source_file`/`source_row`, or
   `document_id` + `page` + `sha256`, or `analysis_id` + `methodology_version`.
2. **How was it computed?** The metric code plus the formula row in §4.3.
3. **What was assumed?** The A-codes attached to the analysis.
4. **What could make it wrong?** The L-codes attached to the analysis.

A response that cannot answer all four is a defect, not a design choice.

---

## 8. Unresolved engine decisions

| # | Decision | Recommendation | Deadline |
|---|---|---|---|
| ED1 | E2 claim corpus | Curate 10–20 real posts incl. negative controls (AD1) | before Phase 5 |
| ED2 | OCR provider in deployment | PyMuPDF text + rendered-page OCR via vision model for scans; test on the HDFC PDF | Phase 5 |
| ED3 | Whether E2's return-claim context uses rolling windows or a single period | Rolling windows of the same length, minimum 10; report the count | Phase 5 |
| ED4 | Report PDF generation | Server HTML + browser print; revisit only if a judge requires a PDF file | Phase 6 |
| ED5 | Registration reference data | Not collected; keep `UNVERIFIABLE` rather than inventing a registry | Phase 7+ |
| ED6 | E3 caching by `input_hash` | Yes for E3 only (deterministic); no for E1/E2 with user content | Phase 4 |
