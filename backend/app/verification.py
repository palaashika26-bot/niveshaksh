"""Compare a structured financial claim with the archived filed line."""

from asyncio import to_thread
from datetime import date
from decimal import Decimal
import re

from sqlalchemy import text

from .jobs import JobFailure


UNITS = {"INR_crore": Decimal(1), "INR_lakh": Decimal("0.01"),
         "INR_million": Decimal("0.1"), "INR_per_share": Decimal(1)}


def evidence(row):
    if not (row["document_id"] and row["sha256"] and row["title"] and row["line_item"]):
        return None
    location = row["filed_location"]
    pdf_locator = row["page"] and row["page_count"] and row["page"] <= row["page_count"]
    html_locator = row["mime_type"] == "text/html" and location and "table" in location.lower()
    if not (pdf_locator or html_locator):
        return None
    snippet = None
    if row["page_text"]:
        page_text = " ".join(row["page_text"].split())
        index = page_text.casefold().find(row["line_item"].casefold())
        if index >= 0:
            snippet = page_text[max(index - 45, 0): index + len(row["line_item"]) + 55]
    return {
        "document_id": str(row["document_id"]), "title": row["title"], "doc_type": row["doc_type"],
        "reporting_period": row["reporting_period"],
        "publication_date": row["publication_date"].isoformat() if row["publication_date"] else None,
        "page": row["page"], "location": location, "line_item": row["line_item"], "snippet": snippet,
        "sha256": row["sha256"], "source_url": row["source_url"], "source_tier": row["tier"],
    }


def verify(connection, claim):
    params = {
        "symbol": claim["instrument_symbol"], "metric": claim["metric"],
        "start": date.fromisoformat(claim["period"]["start"]), "end": date.fromisoformat(claim["period"]["end"]),
    }
    rows = connection.execute(text("""
        SELECT f.id, f.value, f.unit, f.basis, f.statement_type, f.variant, f.document_id,
               f.page, f.line_item, f.source_file, f.source_row, f.source_column, metric.filed_location,
               d.title, d.doc_type::text AS doc_type, d.reporting_period, d.publication_date, d.sha256,
               d.source_url, d.mime_type, d.page_count, d.extraction_status::text AS extraction_status,
               p.text AS page_text, s.tier::text AS tier
        FROM v_latest_metric AS f
        JOIN financial_metrics AS metric ON metric.id = f.id
        JOIN data_sources AS s ON s.id = f.data_source_id
        LEFT JOIN company_documents AS d ON d.id = f.document_id
        LEFT JOIN document_pages AS p ON p.document_id = d.id AND p.page_number = f.page
        WHERE f.symbol = :symbol AND f.metric_code::text = :metric AND f.period_start = :start AND f.period_end = :end
          AND f.value IS NOT NULL
        ORDER BY f.source_row, f.id
    """), params).mappings().all()
    if not rows and not connection.execute(text("""
        SELECT EXISTS (SELECT FROM analysis_results WHERE session_id = CAST('00000000-0000-0000-0000-000000000000' AS uuid)
                       AND analysis_type = 'data_quality' AND status = 'succeeded')
    """)).scalar_one():
        raise JobFailure("DATA_UNAVAILABLE", "The financial research dataset has not been loaded.")

    metric = claim["metric"]
    unit = "INR_per_share" if metric == "eps_basic" else "INR_crore"
    tolerance = Decimal("0.005") if metric == "eps_basic" else Decimal("0.5")
    claimed = Decimal(str(claim["claimed_value"])) * UNITS[claim["claimed_unit"]]
    wording = claim["claim_text"].casefold()
    filed = [row for row in rows if row["statement_type"] == "as_filed"]
    same_basis = [row for row in filed if row["basis"] == claim["basis"] and row["unit"] == unit]
    derived = metric == "revenue" and re.search(r"\b(?:after|net of|less|excluding)\s+(?:the\s+)?excise(?:\s+duty)?\b", wording)
    variant = "derived" if derived else "primary"
    selected = next((row for row in same_basis if row["variant"] == variant and evidence(row)), None)
    cited = evidence(selected) if selected else None
    vendor = next((row for row in rows if row["statement_type"] == "vendor_standardised" and row["unit"] == unit), None)

    result = {
        "outcome": {
            "verdict": "INCONCLUSIVE", "metric": metric, "claimed_value": float(claimed), "claimed_unit": unit,
            "filed_value": None, "difference": None, "difference_pct": None,
            "tolerance": {"absolute": float(tolerance), "unit": unit}, "period_match": bool(rows),
            "basis_match": bool(same_basis), "evidence_quality": "vendor_only" if vendor and not filed else "no_filing",
        },
        "evidence": [], "limitations": [], "assumptions": [], "missing_data": [], "related_filings": [],
        "vendor_context": {
            "value": float(vendor["value"]), "unit": vendor["unit"], "source_file": vendor["source_file"],
            "source_row": vendor["source_row"], "source_column": vendor["source_column"], "source_tier": "T3",
        } if vendor and vendor["source_file"] and vendor["source_row"] and vendor["source_column"] else None,
    }
    for row in filed:
        if not row["variant"].startswith("corroborating") and (item := evidence(row)):
            if (not selected or row["id"] != selected["id"]) and not (row["variant"] == "derived" and not derived):
                result["related_filings"].append({
                    "value": float(row["value"]), "unit": row["unit"], "basis": row["basis"],
                    "variant": row["variant"], "line_item": row["line_item"], "evidence": item,
                })

    if selected and selected["extraction_status"] == "ocr_required":
        result["limitations"].append({"id": "L9", "text": "The filed figure was transcribed from the rendered page."})

    alternate_definition = metric == "net_income" and re.search(
        r"\b(?:includ(?:e[sd]?|ing)|with)\s+(?:non[- ]controlling interests?|nci)\b|"
        r"\b(?:exclud(?:e[sd]?|ing)|before|without)\s+exceptional items\b", wording,
    )
    if selected and ((metric == "revenue" and "definition unknown" in selected["line_item"].casefold()
                      and "total income" not in wording) or alternate_definition):
        path = "definition_unresolved"
        reason = "Identify the accounting line used in the claim. The filed line and any alternative definitions are listed separately."
        result["evidence"] = [cited]
        result["outcome"]["evidence_quality"] = "direct_filed_match"
    elif selected:
        value = selected["value"]
        diff = claimed - value
        matches = abs(diff) <= tolerance
        result["outcome"].update(
            verdict="SUPPORTED" if matches else "CONTRADICTED", filed_value=float(value), difference=float(diff),
            difference_pct=float(diff / value) if value else None,
            evidence_quality="filed_derived" if derived else "direct_filed_match",
            verification_path="exact_match_within_tolerance" if matches else "outside_tolerance",
        )
        result["evidence"] = [cited]
        result["explanation"] = ("The claimed figure matches the cited figure within the stated tolerance." if matches
                                 else "The claimed figure differs from the cited figure by more than the stated tolerance.")
        if derived:
            result["assumptions"].append({"id": "E1-derived", "text": "The comparison deducts filed excise duty from filed revenue."})
        return result
    elif filed and not same_basis:
        path = "basis_mismatch"
        reason = "No eligible figure is available on the requested accounting basis. Related figures are shown for context."
        result["outcome"]["evidence_quality"] = "alternative_basis"
    elif any(row["variant"] == variant for row in same_basis):
        path = "document_not_collected"
        reason = "A numerical comparison needs a verifiable document and page or HTML table locator."
    elif not rows:
        path = "period_not_covered"
        reason = "The collected financial metrics do not cover this instrument, metric and quarter."
    else:
        path = "no_filed_value"
        reason = "The collection lacks a filed value matching the requested definition and basis. A vendor value cannot settle it."
    result["outcome"]["verification_path"] = path
    result["missing_data"] = [{"code": path, "what": "Comparable filed evidence", "why": reason}]
    result["explanation"] = reason
    return result


def _verify(database_engine, claim):
    with database_engine.connect() as connection:
        return verify(connection, claim)


async def verify_claim(database_engine, claim):
    return await to_thread(_verify, database_engine, claim)
