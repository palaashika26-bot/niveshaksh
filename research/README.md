# Research Input — Read-Only Reference

This folder does not contain data. It points to the immutable research dataset that
every Niveshaksh engine is built on.

## Location

```
../Niveshaksh_dataset_2026-11-27/Niveshaksh_dataset/
```

That directory is **78.5 MB across 55 files** and is deliberately excluded from Git
(`.gitignore` rule 32). It is local-only input.

> If this folder is cloned onto a machine without the dataset, the backend cannot be
> seeded and the research numbers cannot be reproduced. Obtain the dataset separately;
> never substitute generated or mock data for it.

## What it contains

| Path (relative to dataset root) | Contents | Verified |
|---|---|---|
| `doc/datasetA/ohlcv/` | Daily OHLCV: RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, `^NSEI` | 248 rows each; RELIANCE 249 (known bad bar, dropped by script) |
| `doc/datasetA/nav/` | Daily NAV, 3 direct-growth schemes (120716, 122639, 118955) | 247 rows each |
| `doc/datasetA/nav/AMFI_NAVAll_2026-11-26.txt` | Official AMFI snapshot | 18,311 lines |
| `doc/datasetA/corporate_actions/` | 9 cash dividends, 0 splits/bonus | Secondary source (Yahoo) |
| `doc/datasetB/documents/` | 21 original company documents + `document_manifest.json` | **21/21 SHA-256 match** |
| `doc/datasetB/quarterly_financials/` | 5 companies × 4 quarters, vendor-standardised | 4 rows each |
| `scripts/risk_return.py`, `scripts/evidence.py` | Calculation core (Engine 3 + Engine 1 logic) | Reproduce results byte-for-byte |
| `results/*.csv` | 9 documented outputs | All 9 regenerated identical (SHA-256) |
| `feasibility_report.md` | Findings, assumptions A1–A6 / E1–E4, limitations | Source of truth for method |
| `niveshaksh/00_overview.md` | Engine architecture, file→engine mapping, source tiers T1–T5 | — |
| `doc/HANDOFF_NOTES.md` | Collection log, verification, known gaps | — |

Study window: **2025-11-26 → 2026-11-26**. There is no live market data in this project.

## Immutability rules

1. **Never edit, rename, move or delete anything inside the dataset directory.**
2. **Never overwrite `results/*.csv` in place.** To regenerate, copy the dataset to a
   temp directory and run the scripts there (see root `README.md`).
3. **Never treat vendor values as ground truth.** Filed (T1) values win. See
   `docs/00_DATA_AUDIT.md` §4.
4. **Never fabricate a document, filing, NAV series or claim** to fill a gap. Gaps are
   reported as gaps (`L1`–`L11` in the audit).
5. Any figure shown to a user must be traceable to `source_file` + `source_row` or to
   `filed_document` + `filed_location`.

## Regenerating the numbers

```powershell
$src = "..\Niveshaksh_dataset_2026-11-27\Niveshaksh_dataset"
$dst = "$env:TEMP\niv_check"
Copy-Item $src $dst -Recurse -Force
& "$env:TEMP\niv_venv\Scripts\python.exe" "$dst\scripts\risk_return.py"
& "$env:TEMP\niv_venv\Scripts\python.exe" "$dst\scripts\evidence.py"
```

`risk_return.py` must run before `evidence.py` (the second reads `results/anomaly_log.csv`).

## Where the numbers go next

- The 9 small result CSVs are seeded into `backend/data/` in Phase 3 and loaded into
  PostgreSQL. The originals here stay untouched as the reference copy.
- The 21 PDFs are used read-only by Engine 1's document viewer and by PyMuPDF extraction.
  HDFC Bank's results PDF is a scan with a corrupted text layer (audit item `L9`) — its
  values are transcribed in `scripts/evidence.py` and must be migrated verbatim.

See `docs/00_DATA_AUDIT.md` for the full inventory, provenance tiers and limitation register.
