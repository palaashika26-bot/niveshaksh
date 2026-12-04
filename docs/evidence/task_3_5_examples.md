# Task 3.5 observed requests and responses

Recorded on 3 December 2026 with the in-process test client against a disposable PostgreSQL 16 database holding the synthetic fixture rows from `backend/tests/test_routes.py`. Engine states and NAV provenance reflect the contract checks in Task 3.6. Engine-backed examples show `DATA_UNAVAILABLE` while the integrations are pending.

## System

`GET /api/v1/system/status`

HTTP 200

```json
{
  "data": {
    "dataset": {
      "window_start": "2025-11-26",
      "window_end": "2026-11-26",
      "instruments": 2,
      "funds": 1,
      "documents": 0,
      "anomaly_flags": 2,
      "reconciliation_rows": 0,
      "methodology_version": "niv-1.0.0"
    },
    "engines": [
      {
        "id": "E1",
        "state": "degraded",
        "note": "verify_claim: Engine 1 (Phase 4) is not available yet."
      },
      {
        "id": "E2",
        "state": "degraded",
        "note": "analyze_claim: Engine 2 (Phase 5) is not available yet."
      },
      {
        "id": "E3",
        "state": "degraded",
        "note": "analyze_risk: Engine 3 (Phase 4) is not available yet.; market_returns: Engine 3 (Phase 4) is not available yet.; market_metrics: Engine 3 (Phase 4) is not available yet.; fund_metrics: Engine 3 (Phase 4) is not available yet."
      },
      {
        "id": "E4",
        "state": "degraded",
        "note": "compose_report: Engine 4 (Phase 5) is not available yet.; render_report_html: Engine 4 (Phase 5) is not available yet."
      }
    ],
    "known_limitations": [
      "L1",
      "L3",
      "L4",
      "L5",
      "L10"
    ]
  },
  "meta": {
    "request_id": "req_01M8X5P5YMZEKQPNB8G520A4ZH",
    "generated_at": "2026-12-03T05:22:58.239261Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": []
  }
}
```

## Market data

`GET /api/v1/market/ZZTEST.NS/history?fields=ohlcv&limit=2`

HTTP 200

```json
{
  "data": {
    "symbol": "ZZTEST.NS",
    "currency": "INR",
    "adjustment": {
      "dividends_applied": false,
      "splits_in_window": 0,
      "basis": "raw close, unadjusted"
    },
    "series": [
      {
        "date": "2025-11-26",
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 1000,
        "dividend": 0.0
      },
      {
        "date": "2025-11-27",
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 1000,
        "dividend": 0.0
      }
    ],
    "count": 70,
    "source_file": "synthetic.csv"
  },
  "meta": {
    "request_id": "req_01M8X5P627M2ZQBCPXK91JXE2V",
    "generated_at": "2026-12-03T05:22:58.266312Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice.",
      "Historical figures describe a single past period and do not predict future outcomes."
    ]
  }
}
```

## Market data (engine pending)

`GET /api/v1/market/ZZTEST.NS/metrics`

HTTP 503

```json
{
  "error": {
    "code": "DATA_UNAVAILABLE",
    "message": "Engine 3 (Phase 4) is not available yet.",
    "details": [],
    "request_id": "req_01M8X5P6320MMB2TH3CPAGRBSQ"
  }
}
```

## Mutual funds

`GET /api/v1/funds/ZZ0001/nav?limit=2`

HTTP 200

```json
{
  "data": {
    "fund_id": "ZZ0001",
    "currency": "INR",
    "units": "NAV per unit",
    "series": [
      {
        "date": "2025-11-26",
        "nav": 10.0
      },
      {
        "date": "2025-11-27",
        "nav": 11.0
      }
    ],
    "count": 5,
    "provenance": {
      "primary_source": null,
      "history_source": "Yahoo Finance OHLCV",
      "reconciliation": null,
      "tier": "T3"
    }
  },
  "meta": {
    "request_id": "req_01M8X5P63CDSHMYD21P6VDVZCG",
    "generated_at": "2026-12-03T05:22:58.302662Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice.",
      "Historical figures describe a single past period and do not predict future outcomes."
    ]
  }
}
```

## Engine 1 submit

`POST /api/v1/verification/analyze`

```json
{
  "claim_text": "ZZ test net profit claim",
  "instrument_symbol": "ZZTEST.NS",
  "metric": "net_income",
  "claimed_value": 13884,
  "claimed_unit": "INR_crore",
  "period": {
    "label": "Q2 FY27",
    "start": "2026-07-01",
    "end": "2026-09-30"
  }
}
```

HTTP 202

```json
{
  "data": {
    "analysis_id": "a1facc14-2b49-432f-b8d7-03c79fa3072a",
    "engine": "E1",
    "status": "queued",
    "poll_url": "/api/v1/verification/a1facc14-2b49-432f-b8d7-03c79fa3072a",
    "estimated_seconds": 2
  },
  "meta": {
    "request_id": "req_01M8X5P645T2AVQ6HN03HYSCC7",
    "generated_at": "2026-12-03T05:22:58.329020Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice."
    ]
  }
}
```

## Engine 2 submit

`POST /api/v1/claims/analyze`

```json
{
  "text": "Guaranteed 40% returns in 3 months! Act now."
}
```

HTTP 202

```json
{
  "data": {
    "analysis_id": "001b2065-6135-42d2-a20e-3091b591431c",
    "engine": "E2",
    "status": "queued",
    "poll_url": "/api/v1/claims/001b2065-6135-42d2-a20e-3091b591431c",
    "upload_id": "0dccfd58-ea3a-45e8-a371-5e2e7cf0af31",
    "estimated_seconds": 12
  },
  "meta": {
    "request_id": "req_01M8X5P65TJCWJMGZWJK3DDBWQ",
    "generated_at": "2026-12-03T05:22:58.371167Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice.",
      "This tool analyses content. It does not determine whether any person or entity has committed fraud or violated the law."
    ]
  }
}
```

## Engine 3 submit

`POST /api/v1/risk/analyze`

```json
{
  "instrument_symbol": "ZZTEST.NS",
  "from": "2025-11-26",
  "to": "2026-02-03"
}
```

HTTP 202

```json
{
  "data": {
    "analysis_id": "2e6e5bbb-a355-4a6c-9e23-c24f9afbaca7",
    "engine": "E3",
    "status": "queued",
    "poll_url": "/api/v1/risk/2e6e5bbb-a355-4a6c-9e23-c24f9afbaca7"
  },
  "meta": {
    "request_id": "req_01M8X5P66HC4XWG4F3SCBHWMJ8",
    "generated_at": "2026-12-03T05:22:58.393164Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice.",
      "Historical figures describe a single past period and do not predict future outcomes."
    ]
  }
}
```

## Anomalies

`GET /api/v1/anomalies?symbol=ZZTEST.NS&limit=1`

HTTP 200

```json
{
  "data": {
    "items": [
      {
        "anomaly_id": 12,
        "symbol": "ZZTEST.NS",
        "date": "2025-11-30",
        "test": "volume_spike_3sigma_60d",
        "value": 3.1,
        "z_score": 3.5,
        "classification": "explained_by_disclosure",
        "explanation": null,
        "disclosure_ref": null,
        "ex_date_ref": null,
        "data_quality_note": null,
        "provenance": {
          "source_file": "synthetic.csv",
          "source_row": 5
        }
      }
    ],
    "count": 2,
    "classification_totals": {
      "explained_by_disclosure": 1,
      "explained_by_corporate_action": 0,
      "unexplained": 1,
      "n_a": 0
    }
  },
  "meta": {
    "request_id": "req_01M8X5P6772RAYDX77DHNBXR5K",
    "generated_at": "2026-12-03T05:22:58.416200Z",
    "methodology_version": "niv-1.0.0",
    "disclaimers": [
      "Educational information only. Not investment advice.",
      "Unexplained means no event data was collected, not that no cause exists."
    ]
  }
}
```

## Reports (unknown analysis reference)

`POST /api/v1/reports/generate`

```json
{
  "title": "ZZ test",
  "analysis_refs": [
    {
      "engine": "E3",
      "analysis_id": "00000000-0000-4000-8000-000000000000"
    }
  ]
}
```

HTTP 404

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Analysis 00000000-0000-4000-8000-000000000000 was not found.",
    "details": [],
    "request_id": "req_01M8X5P67RSDNB613VB93JCRMW"
  }
}
```

## Engine 1 poll (engine pending)

`GET /api/v1/verification/a1facc14-2b49-432f-b8d7-03c79fa3072a`

HTTP 503

```json
{
  "error": {
    "code": "DATA_UNAVAILABLE",
    "message": "Engine 1 (Phase 4) is not available yet.",
    "details": [],
    "request_id": "req_01M8X5P685GT7C9G53FTY5GEZ8"
  }
}
```
