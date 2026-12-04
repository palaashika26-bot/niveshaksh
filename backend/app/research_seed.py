"""Import the frozen study into PostgreSQL in one transaction."""

import csv
import io
import json
import re
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path, PurePosixPath
from uuid import NAMESPACE_URL, UUID, uuid5
from zipfile import ZipFile

import pymupdf
from sqlalchemy import text
from sqlalchemy.engine import Connection

from .api_models import METHODOLOGY_VERSION


DOCUMENTS = "doc/datasetB/documents"
INDEX = "^NSEI"
SYSTEM_SESSION = UUID(int=0)
SYMBOLS = {
    "RELIANCE": "Reliance Industries", "TCS": "Tata Consultancy Services",
    "INFY": "Infosys", "HDFCBANK": "HDFC Bank", "ICICIBANK": "ICICI Bank",
}
FUND_CATEGORIES = {"120716": "Index", "122639": "Flexi Cap", "118955": "Flexi Cap"}
METRIC_COLUMNS = {"revenue": "revenue", "net_income": "netIncome", "eps_basic": "eps"}


class ResearchFiles:
    def __init__(self, names, read):
        self.names = sorted(names)
        self.read = read

    def matching(self, prefix, suffix):
        return [name for name in self.names if name.startswith(prefix) and name.endswith(suffix)]

    def only(self, prefix, suffix):
        name, = self.matching(prefix, suffix)
        return name

    def csv(self, name):
        return list(csv.DictReader(io.StringIO(self.read(name).decode("utf-8-sig"), newline="")))


@contextmanager
def research_files(path: Path):
    if path.is_dir():
        if not (path / "results").is_dir():
            path = path / "Niveshaksh_dataset"
        yield ResearchFiles((p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()),
                            lambda name: (path / name).read_bytes())
        return
    prefix = "Niveshaksh_dataset/"
    with ZipFile(path) as archive:
        yield ResearchFiles((name.removeprefix(prefix) for name in archive.namelist() if name.startswith(prefix)),
                            lambda name: archive.read(prefix + name))


def upsert(connection, table, key, rows, *, json_columns=()):
    if not rows:
        return
    # Identifiers come from the fixed seed mappings below. Only values come from the archive.
    columns = list(rows[0])
    values = [f"CAST(:{name} AS jsonb)" if name in json_columns else f":{name}" for name in columns]
    updates = [f"{name} = EXCLUDED.{name}" for name in columns if name not in key]
    connection.execute(text(f"""
        INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(values)})
        ON CONFLICT ({', '.join(key)}) DO UPDATE SET {', '.join(updates)}
    """), rows)


def quarter_start(end: date) -> date:
    return date(end.year, ((end.month - 1) // 3) * 3 + 1, 1)


def seed_markets(connection, files, sources):
    market_source = sources["yahoo_ohlcv"]
    upsert(connection, "instruments", ("symbol",), [
        {"symbol": INDEX, "name": "NIFTY 50", "instrument_type": "index", "exchange": "NSE",
         "benchmark_symbol": None, "data_source_id": market_source},
        *({"symbol": f"{ticker}.NS", "name": name, "instrument_type": "stock", "exchange": "NSE",
           "benchmark_symbol": INDEX, "data_source_id": market_source} for ticker, name in SYMBOLS.items()),
    ])
    prices = [{
        "symbol": row["ticker"], "trade_date": date.fromisoformat(row["date"]),
        **{col: Decimal(row[col]) for col in ("open", "high", "low", "close")},
        "volume": int(Decimal(row["volume"])), "adjustment_status": "raw", "data_source_id": market_source,
        "source_file": row["source_file"], "source_row": int(row["source_row"]),
    } for row in files.csv("results/daily_returns.csv")]
    upsert(connection, "market_prices", ("symbol", "trade_date", "adjustment_status"), prices)

    path = files.only("doc/datasetA/corporate_actions/", ".csv")
    cross_checks = {
        ("TCS.NS", "2026-10-14"): "TCS Q2 FY27 financial results, p.1",
        ("INFY.NS", "2026-11-03"): "Infosys Q2 FY27 consolidated results, note 2",
    }
    actions = []
    for row in files.csv(path):
        check = cross_checks.get((row["ticker"], row["ex_date"]))
        actions.append({
            "symbol": row["ticker"], "action_type": row["action_type"].replace(" ", "_"),
            "amount_per_share": Decimal(row["amount_per_share_inr"]), "ex_date": date.fromisoformat(row["ex_date"]),
            "data_source_id": sources["yahoo_corporate_actions"], "source_file": PurePosixPath(path).name,
            "verified": bool(check),
            "verified_note": f"Vendor ex-date matches the date labelled record date in {check}." if check else row["source"],
        })
    upsert(connection, "corporate_actions", ("symbol", "action_type", "ex_date"), actions)
    return len(prices), len(actions)


def seed_funds(connection, files, sources):
    snapshot = files.only("doc/datasetA/nav/AMFI_NAVAll_", ".txt")
    official = {}
    for line in files.read(snapshot).decode("utf-8-sig", errors="replace").splitlines():
        fields = line.split(";")
        code = fields[0]
        if code in FUND_CATEGORIES:
            official[code] = (Decimal(fields[-2]), datetime.strptime(fields[-1], "%d-%b-%Y").date())

    schemes, nav = [], []
    for name in files.matching("doc/datasetA/nav/", "_mfapi_daily_nav.csv"):
        history = files.csv(name)
        fund_id = history[0]["scheme_code"]
        official_value, official_date = official[fund_id]
        schemes.append({
            "fund_id": fund_id, "name": history[0]["scheme_name"], "category": FUND_CATEGORIES[fund_id],
            "plan": "Direct", "option": "Growth", "benchmark_symbol": INDEX,
            "benchmark_note": "NIFTY 50 price index. A total-return benchmark was not collected.",
            "data_source_id": sources["amfi_snapshot"], "official_nav": official_value,
            "official_nav_date": official_date, "official_nav_source": PurePosixPath(snapshot).name,
        })
        nav.extend({
            "fund_id": fund_id, "nav_date": date.fromisoformat(row["date"]), "nav": Decimal(row["nav"]),
            "data_source_id": sources["mfapi_nav"], "source_file": PurePosixPath(name).name, "source_row": number,
        } for number, row in enumerate(history, 2))
    upsert(connection, "fund_schemes", ("fund_id",), schemes)
    upsert(connection, "fund_nav", ("fund_id", "nav_date"), nav)
    return len(schemes), len(nav)


def document_type(label):
    label = label.lower()
    for phrase, kind in (
        ("annual report", "annual_report"), ("transcript", "earnings_transcript"),
        ("presentation", "investor_presentation"), ("media release", "media_release"),
        ("release", "press_release"), ("performance review", "press_release"), ("results", "financial_results"),
    ):
        if phrase in label:
            return kind
    return "other"


def verified_documents(files):
    manifest = json.loads(files.read(f"{DOCUMENTS}/document_manifest.json"))
    if len(manifest) != 21 or len({row["file"] for row in manifest}) != len(manifest):
        raise ValueError("Expected 21 distinct documents in the research manifest.")
    for entry in manifest:
        name = entry["file"]
        if PurePosixPath(name).name != name or "\\" in name:
            raise ValueError("The research manifest must use document basenames.")
        data = files.read(f"{DOCUMENTS}/{name}")
        if sha256(data).hexdigest() != entry["sha256"] or len(data) != entry["size_bytes"]:
            raise ValueError(f"Document bytes do not match the manifest for {name}.")
    return manifest


def seed_documents(connection, files, manifest, sources):
    documents = {}
    for entry in manifest:
        name, period = entry["file"], entry["period"]
        relative = f"{DOCUMENTS}/{name}"
        digest = entry["sha256"]
        document_id = uuid5(NAMESPACE_URL, f"niveshaksh:document:{digest}")
        publication = entry["publication_date"]
        full_date = date.fromisoformat(publication) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", publication) else None
        quarter = re.match(r"Q([12]) FY27", period)
        period_end = {"1": date(2026, 6, 30), "2": date(2026, 9, 30)}[quarter[1]] if quarter else None
        pdf = name.lower().endswith(".pdf")
        pages, page_count = [], None
        status, notes = "pending", "Use the audited HTML table and column locator."
        if pdf:
            scanned = name == "HDFCBANK_Q2FY27_financial_results.pdf"
            with pymupdf.open(stream=files.read(relative), filetype="pdf") as document:
                page_count = len(document)
                if not scanned:
                    pages = [page.get_text().replace("\x00", "") for page in document]
            status = "ocr_required" if scanned or not any(page.strip() for page in pages) else "extracted"
            notes = "The text layer is unreliable. Use transcribed values and rendered page locators." if scanned else None
        metadata = {
            "symbol": f"{name.split('_')[0]}.NS", "company_name": entry["company"],
            "doc_type": document_type(entry["doc_type"]), "title": f'{entry["company"]} {period} | {entry["doc_type"]}',
            "reporting_period": period, "period_end": period_end, "publication_date": full_date,
            "publication_date_label": publication, "data_source_id": sources["company_filing"],
            "source_url": entry["source_url"], "local_path": relative, "size_bytes": entry["size_bytes"],
            "mime_type": "application/pdf" if pdf else "text/html", "page_count": page_count,
            "extraction_status": status, "text_sha256": sha256("\n".join(pages).encode()).hexdigest() if pages else None,
            "extraction_notes": notes,
        }
        statement = text(f"""
            INSERT INTO company_documents (id, sha256, {', '.join(metadata)})
            VALUES (:id, :sha256, {', '.join(f':{key}' for key in metadata)})
            ON CONFLICT (sha256) DO UPDATE SET {', '.join(f'{key} = EXCLUDED.{key}' for key in metadata)}
            RETURNING id
        """)
        actual_id = connection.execute(statement, {**metadata, "id": document_id, "sha256": digest}).scalar_one()
        documents[name] = actual_id
        upsert(connection, "document_pages", ("document_id", "page_number"), [
            {"document_id": actual_id, "page_number": number, "text": page,
             "char_count": len(page), "extraction_method": "pymupdf"}
            for number, page in enumerate(pages, 1)
        ])
    return documents


def seed_financials(connection, files, documents, sources):
    rows = files.csv("results/reconciliation.csv")
    vendor, filed, seen = {}, [], Counter()
    for number, row in enumerate(rows, 2):
        symbol, metric, period = row["ticker"], row["metric"], row["quarter"]
        end = {"Q1 FY27": date(2026, 6, 30), "Q2 FY27": date(2026, 9, 30)}[period]
        unit = "INR_per_share" if metric == "eps_basic" else "INR_crore"
        status = row["status"]
        variant = "reference" if "REFERENCE" in status else "derived" if "DERIVED" in status else "primary"
        verification = ("verified" if status.startswith("MATCH") else "differs" if status.startswith("DIFFERS")
                        else "different_basis" if variant == "reference" else "not_verifiable")
        basis = "standalone" if variant == "reference" and "standalone" in row["filed_line_item"].lower() else "consolidated"
        base = {"symbol": symbol, "metric_code": metric, "unit": unit, "period_label": period,
                "period_start": quarter_start(end), "period_end": end}
        lookup = (symbol, metric, end)
        if variant == "primary":
            vendor[lookup] = {**base, "basis": "consolidated", "statement_type": "vendor_standardised",
                              "variant": "primary", "value": Decimal(row["vendor_value"]),
                              "data_source_id": sources["vendor_financials"], "source_file": row["vendor_source_file"],
                              "source_row": int(row["vendor_row"]), "source_column": row["vendor_column"],
                              "verification_status": verification}
        if not row["filed_value"]:
            continue
        seen[lookup, basis, variant] += 1
        if seen[lookup, basis, variant] > 1:
            prior = next(item for item in filed if item["symbol"] == symbol and item["metric_code"] == metric
                         and item["period_end"] == end and item["basis"] == basis and item["variant"] == variant)
            if prior["value"] != Decimal(row["filed_value"]):
                raise ValueError(f"Conflicting {variant} research values for {lookup}.")
            variant = f"corroborating_{number}"
        location = row["filed_location"]
        page = re.match(r"p\.(\d+)", location)
        filed.append({**base, "basis": basis, "statement_type": "as_filed", "variant": variant,
                      "value": Decimal(row["filed_value"]), "document_id": documents[PurePosixPath(row["filed_document"]).name],
                      "page": int(page[1]) if page else None, "line_item": row["filed_line_item"], "filed_location": location,
                      "data_source_id": sources["company_filing"], "source_file": "reconciliation.csv", "source_row": number,
                      "verification_status": verification,
                      "tolerance_abs": Decimal("0.005") if metric == "eps_basic" else Decimal("0.5")})

    for path in files.matching("doc/datasetB/quarterly_financials/", ".csv"):
        name = PurePosixPath(path).name
        symbol = name.split("_")[0]
        for number, row in enumerate(files.csv(path), 2):
            end = date.fromisoformat(row["date"])
            for metric, column in METRIC_COLUMNS.items():
                key = (symbol, metric, end)
                if key in vendor or not row[column]:
                    continue
                value = Decimal(row[column])
                vendor[key] = {
                    "symbol": symbol, "metric_code": metric, "value": value if metric == "eps_basic" else value / 10_000_000,
                    "unit": "INR_per_share" if metric == "eps_basic" else "INR_crore", "period_label": row["period"],
                    "period_start": quarter_start(end), "period_end": end, "basis": "consolidated",
                    "statement_type": "vendor_standardised", "variant": "primary", "data_source_id": sources["vendor_financials"],
                    "source_file": name, "source_row": number, "source_column": column, "verification_status": "unverified",
                }
    key = ("symbol", "metric_code", "period_end", "basis", "statement_type", "variant")
    upsert(connection, "financial_metrics", key, list(vendor.values()))
    upsert(connection, "financial_metrics", key, filed)
    return len(rows)


def seed_results(connection, files):
    archive_flags = {(row["ticker"], row["date"], row["test"]): row for row in files.csv("results/anomaly_log.csv")}
    anomalies = []
    for row in files.csv("results/anomaly_crossref.csv"):
        original = archive_flags.pop((row["ticker"], row["date"], row["test"]))
        classification = "n_a" if row["classification"].startswith("n/a") else row["classification"].replace(" ", "_")
        anomalies.append({
            "symbol": row["ticker"], "trade_date": date.fromisoformat(row["date"]), "test": row["test"],
            "value": Decimal(row["value"]), "z_score": Decimal(row["z_score"]), "classification": classification,
            "explanation": {
                "explained_by_disclosure": "A collected disclosure was within three trading days. Proximity alone cannot establish cause.",
                "explained_by_corporate_action": "A collected corporate action was within three trading days. Proximity alone cannot establish cause.",
                "unexplained": "No matching event was collected.", "n_a": "An index-level event calendar was not collected.",
            }[classification],
            "disclosure_ref": row["disclosures_within_3td"] or None, "ex_date_ref": row["ex_dates_within_3td"] or None,
            "nifty_z_same_day": Decimal(row["nifty_z_same_day"]) if row["nifty_z_same_day"] else None,
            "other_symbols_same_day": row["other_stocks_flagged_same_day"] or None,
            "method": original["method"], "data_quality_note": row["data_quality_note"] or None,
            "source_file": row["source_file"], "source_row": int(row["source_row"]), "methodology_version": METHODOLOGY_VERSION,
        })
    if archive_flags:
        raise ValueError("The anomaly and cross-reference keys differ.")
    upsert(connection, "anomalies", ("symbol", "trade_date", "test"), anomalies)
    baselines = []
    for engine, name in (("E3", "risk_metrics"), ("E3", "fund_checks"), ("E3", "event_study"),
                         ("E3", "event_study_daily"), ("E1", "data_quality"), ("E1", "reconciliation")):
        file = f"results/{name}.csv"
        baselines.append({
            "id": uuid5(NAMESPACE_URL, f"niveshaksh:baseline:{METHODOLOGY_VERSION}:{name}"),
            "engine": engine, "analysis_type": "baseline_metrics" if name == "risk_metrics" else name,
            "status": "succeeded", "session_id": SYSTEM_SESSION, "methodology_version": METHODOLOGY_VERSION,
            "input_hash": "sha256:" + sha256(files.read(file)).hexdigest(), "input_refs": json.dumps({"file": file}),
            "output": json.dumps({"rows": files.csv(file)}),
        })
    upsert(connection, "analysis_results", ("id",), baselines, json_columns=("input_refs", "output"))
    return len(anomalies)


def seed_research(connection: Connection, path: Path) -> dict[str, int]:
    with research_files(path) as files:
        manifest = verified_documents(files)
        sources = dict(connection.execute(text("SELECT code, id FROM data_sources")).all())
        bars, actions = seed_markets(connection, files, sources)
        funds, nav = seed_funds(connection, files, sources)
        documents = seed_documents(connection, files, manifest, sources)
        reconciliations = seed_financials(connection, files, documents, sources)
        anomalies = seed_results(connection, files)
        counts = {"instruments": len(SYMBOLS) + 1, "market_prices": bars, "corporate_actions": actions,
                  "fund_schemes": funds, "fund_nav": nav, "company_documents": len(documents),
                  "reconciliation_rows": reconciliations, "anomalies": anomalies}
        if tuple(counts.values()) != (6, 1488, 9, 3, 741, 21, 39, 69):
            raise ValueError(f"The research dataset row counts differ from the frozen baseline: {counts}")
        return counts
