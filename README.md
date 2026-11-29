# Niveshaksh

**AI-powered financial verification and risk intelligence for Indian retail investors.**

Niveshaksh helps a retail investor answer four questions about a financial claim or a
security they are looking at:

1. **Where did this number come from, and does it match the original filing?**
2. **Does the wording make unrealistic promises, or hide disclosures?**
3. **What returns, risk and losses were historically possible?**
4. **What is verified, what is uncertain, and what should I check myself?**

Niveshaksh reports evidence and open questions. It never gives buy/sell/hold advice,
price targets, or personalised recommendations, and it never claims to prove market
manipulation.

---

## Status

| Phase | Dates | State |
|---|---|---|
| 1 — Research audit and foundation | 28–30 Nov 2026 | in progress |
| 2 — Frontend | 1–5 Dec 2026 | not started |
| 3 — Backend and database | 6–9 Dec 2026 | not started |
| 4 — Engine 1 and Engine 3 | 10–15 Dec 2026 | not started |
| 5 — Engine 2 and Engine 4 | 16–20 Dec 2026 | not started |
| 6 — Integration and deployment | 21–23 Dec 2026 | not started |
| 7 — Testing, docs, submission | 24–30 Dec 2026 | not started |

MVP target: **23 December 2026**. Code freeze: **28 December 2026**. Submission: **30 December 2026**.

---

## Repository layout

```
.
├── docs/                 Project documentation (start with docs/00_DATA_AUDIT.md)
├── research/             Pointer to the read-only research dataset (research/README.md)
├── frontend/             Next.js + React + TypeScript + Tailwind + Recharts   (Phase 2)
├── backend/              FastAPI + pandas + numpy                             (Phase 3)
│   └── data/             Small derived CSVs seeded from the research output
├── db/                   PostgreSQL schema and migrations                     (Phase 3)
├── .env.example          Environment template — copy to .env, never commit .env
└── Niveshaksh_dataset_2026-11-27/   READ-ONLY research input (not in Git)
```

---

## Research input (local only, not committed)

The evidence base lives in `Niveshaksh_dataset_2026-11-27/Niveshaksh_dataset/` and is
**78.5 MB of primary documents**. It is deliberately excluded from Git.

| Content | Detail |
|---|---|
| Market data | Daily OHLCV for RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK and NIFTY 50; daily NAV for 3 mutual funds; 9 cash dividends |
| Financial evidence | 21 original company documents (all SHA-256 verified) + manifest |
| Analysis | `scripts/risk_return.py`, `scripts/evidence.py`, `feasibility_report.md` |
| Results | 9 CSVs, reproducible byte-for-byte |

Study window: **2025-11-26 → 2026-11-26**. No live data.

Read `docs/00_DATA_AUDIT.md` before touching any engine. It records the provenance
tiers, the limitation register (L1–L11), and which vendor figures must never be used.

---

## Toolchain

Verified on this machine: Python 3.12.9 (`py`), Node 24.15.0, npm 11.12.1, Git 2.53.0.

> The `python` alias is broken on this machine. Use `py` or a virtual-environment
> interpreter (`\.venv\Scripts\python.exe`) in every command and script.

---

## Reproducing the research numbers

The dataset directory is read-only input. To regenerate results, work on a copy:

```powershell
$src = "Niveshaksh_dataset_2026-11-27\Niveshaksh_dataset"
$dst = "$env:TEMP\niv_check"
Copy-Item $src $dst -Recurse -Force
py -m venv "$env:TEMP\niv_venv"
& "$env:TEMP\niv_venv\Scripts\python.exe" -m pip install pandas numpy scipy
& "$env:TEMP\niv_venv\Scripts\python.exe" "$dst\scripts\risk_return.py"
& "$env:TEMP\niv_venv\Scripts\python.exe" "$dst\scripts\evidence.py"
```

---

## Version control

The user owns all commits and pushes to
`https://github.com/palaashika26-bot/niveshaksh.git`. The development agent does not
commit, push, open pull requests, or synchronise with the remote.

---

## Documentation

| File | Contents |
|---|---|
| `docs/00_DATA_AUDIT.md` | Verified inventory, reproducibility proof, provenance, limitations, blocking gaps |
| `docs/01_ARCHITECTURE.md` | System architecture, technology decisions, modules, data flow, security, deployment, MVP scope |
| `docs/02_API_CONTRACT.md` | 18 MVP REST endpoints with schemas, validation rules and errors |
| `docs/03_DATABASE_SCHEMA.md` | PostgreSQL schema, ER diagram, indexing, retention, research import plan |
| `docs/04_ENGINE_DESIGN.md` | Four-engine responsibilities, formulas, verdict rules, guards, interaction diagram |

---

## Disclaimer

Niveshaksh is an educational and informational tool. It is not investment advice. It
does not identify confirmed market manipulation. Historical figures describe a single
past period and do not predict future outcomes.
