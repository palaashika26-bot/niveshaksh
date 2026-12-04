"""Analyse user-supplied claim excerpts with grounded spans and deterministic checks."""

import re
from asyncio import to_thread
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text

from .api_models import CONTENT_ONLY
from .claim_extraction import MAX_TEXT, extract_candidates, extract_pages
from .errors import ApiError
from .jobs import JobFailure
from .risk import comparable_return_windows, market_metrics
from .verification import verify


NUMBER = r"[+\-−]?\d+(?:,\d+)*(?:\.\d+)?"
AMOUNT = re.compile(rf"(?P<prefix>[+\-−])?\s*(?:₹|\bINR\b|\bRs\.?)\s*(?P<number>{NUMBER})"
                    r"(?:\s*(?P<unit>crore|lakh|million|per\s+share)\b)?", re.I)
PERCENT = re.compile(rf"(?P<number>{NUMBER})\s*%")
HORIZON = re.compile(r"\b(?:in|within|over|per|for)\s+(?:(\d{1,3})\s+)?(day|week|month)s?\b|\b(daily|weekly|monthly)\b", re.I)
QUARTER = re.compile(r"\bQ([12])\s*FY\s*(?:20)?27\b", re.I)
PERIOD = {"1": ("2026-04-01", "2026-06-30"), "2": ("2026-07-01", "2026-09-30")}
METRICS = {"eps_basic": r"\b(?:basic\s+EPS|basic\s+earnings per share)\b",
           "net_income": r"\b(?:net income|net profit|profit attributable to (?:owners|shareholders))\b",
           "revenue": r"\b(?:revenue(?: from operations)?|total income)\b"}
REGISTRATION = re.compile(r"\bSEBI[\s-]*(?:registered|approved|registration)\b", re.I)
REGISTRATION_ID = re.compile(r"\bIN[A-Z]\d{9}\b", re.I)
RISK_LANGUAGE = re.compile(r"\b(?:market risks?|can (?:fall|decline|lose)|may lose|no (?:guarantee|assurance)|not guaranteed|values? (?:can|may) fluctuate|past performance)\b", re.I)
PROMOTION = re.compile(r"\b(?:invest (?:today|now)|sign up|subscribe (?:now|today)|enrol(?:l)? (?:now|today)|join (?:today|now)|guaranteed? returns?|assured (?:return|profit)s?)\b", re.I)
OFFER = re.compile(r"\b(?:guarantee\w*|assured?|confirm\w*|promise\w*|will (?:earn|get|receive|make))\b", re.I)
NEGATION = re.compile(r"\b(?:no|not|never)\b|n['’]t\b", re.I)
NON_AFFIRMATIVE = re.compile(r"\b(?:not|never|denied|false|hypothetical|suppose|forecast\w*|would report|may report)\b|n['’]t\b", re.I)
RULES = (
    ("E2-R03", "NO_LOSS", "high", r"\b(?:no losses?|risk[- ]free(?!\s+rate\b)|capital protect\w*|double your money)\b", "The wording suggests protection or certainty."),
    ("E2-R04", "URGENCY_PRESSURE", "medium", r"\b(?:limited seats?|act now|last chance|today only|offer ends)\b", "The wording encourages a quick decision."),
    ("E2-R05", "SOCIAL_PROOF_PRESSURE", "medium", r"\b(?:everyone is buying|don['’]t miss|join [\d,]+\s*\+)\b", "The wording relies on social pressure or a stated participation count."),
    ("E2-R10", "CREDENTIAL_AMBIGUITY", "low", r"\b(?:ex[- ]banker|(?:insider|fund manager)\s+(?:tips?|picks?|secrets?))\b", "The excerpt invokes a credential without identifying an affiliation."),
    ("E2-R11", "PAYMENT_PRESSURE", "high", r"\b(?:pay|send|transfer)\b[^.!?\n]{0,55}\b(?:personal (?:account|upi)|private upi)\b|\b(?:move|message|contact|dm) us on (?:whatsapp|telegram)\b", "The excerpt requests a payment or a move to another channel."),
    ("E2-R12", "ASSET_CLASS_MISMATCH", "low", r"\b(?:equity[- ]like|stock[- ]like) returns?\b[^.!?\n]{0,40}\b(?:debt|bond|hybrid)\b", "The wording compares an equity-like return with another asset class."),
)


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    kind: str


def indicator(rule, code, severity, excerpt, start, explanation):
    return {"rule_id": rule, "code": code, "severity": severity, "span": [start, start + len(excerpt)],
            "trigger_text": excerpt, "explanation": explanation}


def makes_offer(excerpt):
    return any(not NEGATION.search(excerpt[max(0, hit.start() - 20):hit.start()]) for hit in OFFER.finditer(excerpt))


def language_indicators(source):
    findings = []
    for rule, code, severity, pattern, explanation in RULES:
        if hit := re.search(pattern, source, re.I):
            findings.append(indicator(rule, code, severity, hit[0], hit.start(), explanation))
    guarantee = r"(?:guarantee\w*|assured|confirmed)"
    returns = r"(?:returns?|profits?|gains?)"
    gap = r"(?:[\s-]+[\w%+.,₹-]+){0,6}[\s-]+"
    for hit in re.finditer(rf"\b(?:{guarantee}{gap}{returns}|{returns}{gap}{guarantee})\b", source, re.I):
        context = source[max(0, hit.start() - 16):hit.end()]
        if not NEGATION.search(context):
            findings.append(indicator("E2-R01", "GUARANTEED_RETURN", "high", hit[0], hit.start(), "The wording presents a financial return as certain."))
            break
    for part in re.finditer(r"(?:[^.!?\n]|\.(?=\d))+", source):
        excerpt = part[0]
        if makes_offer(excerpt) and (quoted := PERCENT.search(excerpt)) and HORIZON.search(excerpt):
            findings.append(indicator("E2-R02", "FIXED_RETURN_PROMISE", "high", quoted[0], part.start() + quoted.start(),
                                      "A percentage is promised for a stated horizon."))
            break
    if (amount := re.search(rf"(?:₹|\bINR\s*){NUMBER}\s+by\s+\w+", source, re.I)) and makes_offer(source):
        findings.append(indicator("E2-R06", "PRECISE_FUTURE_VALUE", "medium", amount[0], amount.start(), "The excerpt quotes a precise future amount."))
    if (registered := REGISTRATION.search(source)) and not REGISTRATION_ID.search(source[max(0, registered.start() - 80):registered.end() + 120]):
        findings.append(indicator("E2-R07", "REGISTRATION_NUMBER_MISSING", "medium", registered[0], registered.start(),
                                  "No registration identifier appears near this phrase in the excerpt."))
    if (offer := PROMOTION.search(source)) and not RISK_LANGUAGE.search(source):
        findings.append(indicator("E2-R08", "RISK_OMISSION", "medium", offer[0], offer.start(),
                                  "The supplied investment pitch does not show a risk warning."))
    if (performance := re.search(rf"\b(?:gained|returned|delivered)\s+{NUMBER}%", source, re.I)) and not (
        HORIZON.search(source) or QUARTER.search(source) or re.search(r"\b20\d{2}\b", source)
    ):
        findings.append(indicator("E2-R09", "HORIZON_MISSING", "low", performance[0], performance.start(),
                                  "The excerpt does not identify a window for the performance figure."))
    return sorted(findings, key=lambda item: (item["span"][0], item["rule_id"]))


def match_instruments(quote, instruments):
    found = []
    for item in instruments:
        names = {item.name, item.symbol}
        if item.kind == "stock":
            names.add(item.symbol.removesuffix(".NS"))
        elif item.kind == "fund":
            names.discard(item.symbol)
        patterns = [re.escape(name) for name in sorted(names, key=lambda name: (-len(name), name)) if name]
        if item.kind == "fund":
            patterns.append(r"scheme\s+(?:code\s+)?" + re.escape(item.symbol))
        if patterns and (hit := re.search(r"(?<!\w)(?:" + "|".join(patterns) + r")(?!\w)", quote, re.I)):
            found.append((item, hit))
    return found


def transcript_from_pages(pages):
    chunks, locations, position = [], [], 0
    for page in pages:
        if not page.text:
            continue
        chunks.append(page.text)
        end = position + len(page.text)
        locations.append((position, end, page))
        position = end + 2
    transcript = "\n\n".join(chunks)
    if len(transcript) > MAX_TEXT:
        raise JobFailure("VALIDATION_ERROR", "The extracted text exceeds 20,000 characters. Submit a shorter excerpt.")
    return transcript, locations


def number_from_match(match):
    digits = match["number"].replace("−", "-")
    if "," in digits and not re.fullmatch(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?", digits):
        return None
    prefix = match.groupdict().get("prefix")
    if prefix:
        if digits.startswith(("-", "+")):
            return None
        digits = prefix.replace("−", "-") + digits
    value = Decimal(digits.replace(",", ""))
    return float(value) if abs(value) <= 10**12 else None


def check_claim(connection, candidate, instrument, number_allowed, verify_numbers):
    quote = candidate.quote
    claim = {"claimed_value": None, "claimed_unit": None, "claimed_period_months": None}
    if REGISTRATION.search(quote):
        return claim, {"status": "UNVERIFIABLE", "reason": "No authoritative registration registry is available in the project."}, None

    metric_matches = [metric for metric, pattern in METRICS.items() if re.search(pattern, quote, re.I)]
    metric = metric_matches[0] if len(metric_matches) == 1 else None
    amounts, percentages, horizons = list(AMOUNT.finditer(quote)), list(PERCENT.finditer(quote)), list(HORIZON.finditer(quote))
    horizon, frequency = None, None
    if len(amounts) == 1 and not percentages:
        amount = amounts[0]
        unit = amount["unit"] or ("per share" if metric == "eps_basic" else None)
        if unit:
            claim.update(claimed_value=number_from_match(amount), claimed_unit="INR_" + re.sub(r"\s+", "_", unit.casefold()))
    elif not amounts and len(percentages) == 1:
        percentage = number_from_match(percentages[0])
        claim.update(claimed_value=percentage / 100 if percentage is not None else None, claimed_unit="percent")
    if len(horizons) == 1:
        span = horizons[0]
        horizon = int(span[1] or 1)
        frequency = ((span[2] or {"daily": "day", "weekly": "week", "monthly": "month"}[span[3].lower()]).lower() + "s")
        if frequency == "months":
            claim["claimed_period_months"] = horizon

    if not verify_numbers:
        return claim, {"status": "NOT_CHECKED", "reason": "Numerical verification was switched off."}, None
    if not number_allowed:
        return claim, {"status": "UNVERIFIABLE", "reason": "The exact digits or page could not be confirmed from the extraction."}, None
    if claim["claimed_value"] is None or instrument is None:
        return claim, {"status": "NOT_VERIFIABLE", "reason": "The quote does not identify one covered instrument and one comparable value."}, None

    if metric and instrument.kind == "stock" and claim["claimed_unit"] != "percent" and claim["claimed_value"] >= 0:
        if NON_AFFIRMATIVE.search(quote):
            return claim, {"status": "NOT_VERIFIABLE", "reason": "The quote is negated or conditional. A filing value alone cannot verify it."}, None
        quarters = {item[1] for item in QUARTER.finditer(quote)}
        bases = {hit.lower() for hit in re.findall(r"\b(?:consolidated|standalone)\b", quote, re.I)}
        if len(quarters) == 1 and len(bases) == 1 and (metric == "eps_basic") == (claim["claimed_unit"] == "INR_per_share"):
            quarter = next(iter(quarters))
            start, end = PERIOD[quarter]
            period = {"label": f"Q{quarter} FY27", "start": start, "end": end}
            try:
                result = verify(connection, {"instrument_symbol": instrument.symbol, "claim_text": quote,
                    "metric": metric, "basis": next(iter(bases)), "period": period,
                    "claimed_value": claim["claimed_value"], "claimed_unit": claim["claimed_unit"]})
            except JobFailure as failure:
                if failure.code != "DATA_UNAVAILABLE":
                    raise
            else:
                return claim, {"status": result["outcome"]["verdict"], "reason": result["explanation"]}, {
                    "engine": "E1", "metric": metric, "period": period, "outcome": result["outcome"], "evidence": result["evidence"],
                }

    if claim["claimed_unit"] == "percent" and (candidate.category in {"return_promise", "fund_performance"} or re.search(r"\breturns?\b", quote, re.I)):
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", quote)
        if len(dates) == 2 and instrument.kind != "fund" and re.search(r"\b(?:price return|total return|dividend-adjusted)\b", quote, re.I):
            try:
                result = market_metrics(connection, instrument.symbol, *(date.fromisoformat(value) for value in dates), 0.06)
            except (ApiError, ValueError):
                pass
            else:
                if [result["period"]["start"], result["period"]["end"]] == dates:
                    metric_name = "price_return" if re.search(r"\bprice return\b", quote, re.I) else "total_return"
                    return claim, {"status": "HISTORICAL_CONTEXT", "reason": "Engine 3 supplied the observed return for the stated window."}, {
                        "engine": "E3", "metric": metric_name, "period": result["period"],
                        "observed_value": result["metrics"][metric_name]["value"], "provenance": result["provenance"],
                    }
        if horizon and frequency and candidate.category == "return_promise" and makes_offer(quote):
            try:
                context = comparable_return_windows(connection, instrument.symbol, horizon, frequency, claim["claimed_value"],
                                                    fund=instrument.kind == "fund")
            except ApiError as error:
                if error.code != "DATA_UNAVAILABLE":
                    raise
                return claim, {"status": "NOT_VERIFIABLE", "reason": "No approved return series is available for this comparison."}, None
            enough = context["windows"] >= 10
            return claim, {"status": "HISTORICAL_CONTEXT" if enough else "INSUFFICIENT_HISTORY",
                           "reason": "Historical windows describe the observed sample only." if enough
                           else "Fewer than ten comparable windows were available in the frozen study."}, {"engine": "E3", **context}
    return claim, {"status": "NOT_VERIFIABLE", "reason": "The available study could not resolve the quote's period, accounting basis or return definition."}, None


def assemble(connection, kind, source, locations, candidates, instruments, job_input):
    claims, entities, numbers, storage = [], {}, [], []
    indicators = language_indicators(source)
    unique = {(candidate.start, candidate.end): candidate for candidate in candidates}
    for i, candidate in enumerate(sorted(unique.values(), key=lambda item: (item.start, item.end)), 1):
        matched = match_instruments(candidate.quote, instruments)
        for item, hit in matched:
            span = candidate.start + hit.start(), candidate.start + hit.end()
            entities[span] = {"text": hit[0], "type": item.kind, "span": list(span)}
        instrument = matched[0][0] if len(matched) == 1 else None
        page = next((page for start, end, page in locations if start <= candidate.start < candidate.end <= end), None)
        allowed = kind == "text" or bool(page and not page.review_numeric_text)
        fields, verification, detail = check_claim(connection, candidate, instrument, allowed, job_input["verify_numbers"])
        claim_id = f"c{i}"
        category = "registration_claim" if REGISTRATION.search(candidate.quote) else (
            "other" if candidate.category == "registration_claim" else candidate.category)
        claims.append({"claim_id": claim_id, "claim_text": candidate.quote, "claim_category": category,
                       "instrument_symbol": instrument.symbol if instrument and instrument.kind != "fund" else None,
                       "verification": verification, **fields})
        if detail:
            numbers.append({"claim_id": claim_id, "instrument": instrument.symbol, "source_span": [candidate.start, candidate.end],
                            "source_page": page.page if page else None, **detail})
        period = (detail or {}).get("period") or {}
        storage.append({"claim_text": candidate.quote, "span_start": candidate.start, "span_end": candidate.end,
                        "claim_category": category, "claimed_value": fields["claimed_value"], "claimed_unit": fields["claimed_unit"],
                        "symbol": claims[-1]["instrument_symbol"], "verification_status": verification["status"],
                        "metric": (detail or {}).get("metric"), "period_label": period.get("label"),
                        "period_start": period.get("start"), "period_end": period.get("end"),
                        "verification_detail": {"verification": verification, "check": detail, "page": page.page if page else None,
                                                "ocr_review": bool(page and page.review_numeric_text)}})
    if not claims and not indicators:
        raise JobFailure("NO_FINANCIAL_CLAIM_FOUND", "No supported financial claim was identified in the supplied excerpt.")

    omissions = []
    if PROMOTION.search(source):
        for code, match, message in (
            ("NO_RISK_DISCLOSURE", RISK_LANGUAGE.search(source), "The supplied excerpt does not show a risk or return-variability warning."),
            ("NO_PRODUCT_IDENTIFICATION", entities, "The supplied excerpt does not identify a covered instrument or fund."),
            ("NO_CLAIM_DATE", (job_input.get("source_context") or {}).get("declared_date") or re.search(r"\b20\d{2}-\d{2}-\d{2}\b", source),
             "The supplied excerpt does not show a claim date."),
        ):
            if not match:
                omissions.append({"code": code, "text": message})
    if any(item["rule_id"] == "E2-R07" for item in indicators):
        omissions.append({"code": "NO_REGISTRATION_NUMBER", "text": "The supplied excerpt does not show a registration number near the registration phrase."})

    extraction_source = "user_text" if kind == "text" else "ocr" if any(page.method == "ocr" for _, _, page in locations) else "pymupdf"
    limits = [{"id": "L10", "text": "The indicator rules are heuristics. No approved public corpus has been evaluated."},
              {"id": "L13", "text": CONTENT_ONLY}]
    if any(page.review_numeric_text for _, _, page in locations):
        limits.append({"id": "L9", "text": "Some extracted digits need review before numerical verification."})
    output = {"extraction": {"input_type": kind, "text_source": extraction_source, "char_count": len(source),
                             "claimed_entities": list(entities.values())},
              "claims": claims, "risk_indicators": indicators, "missing_disclosures": omissions, "numbers_checked": numbers,
              "summary": f"The excerpt contains {len(claims)} extracted claims and {len(indicators)} language indicators.",
              "limitations": limits}
    return output, {"transcript": source, "text_source": extraction_source, "claims": storage}


def _analyze(database_engine, job_input, settings, session_id):
    if not settings.claim_provider_configured:
        raise JobFailure("UPSTREAM_AI_FAILURE", f"{settings.claim_provider_name} has not been configured for claim extraction.")
    upload_id = UUID(job_input["upload_id"])
    with database_engine.connect() as connection:
        upload = connection.execute(text("""
            SELECT upload.kind, upload.content, upload.extracted_text, upload.sha256,
                   EXISTS (SELECT FROM company_documents AS document
                           WHERE document.sha256 = upload.sha256 AND document.extraction_status = 'ocr_required') AS force_ocr
            FROM uploaded_content AS upload
            WHERE upload.id = :id AND upload.session_id = :session AND upload.expires_at > now()
        """), {"id": upload_id, "session": session_id}).mappings().one_or_none()
    if upload is None or upload["sha256"] != job_input["content_sha256"] or upload["kind"] != job_input["input_type"]:
        raise JobFailure("DATA_UNAVAILABLE", "The upload is no longer available for this claim analysis.")
    kind = upload["kind"]
    if kind == "text":
        source, locations = upload["extracted_text"] or "", []
    else:
        try:
            pages = extract_pages(kind, bytes(upload["content"]), settings, force_ocr=upload["force_ocr"])
            source, locations = transcript_from_pages(pages)
        except (OSError, ValueError, TypeError):
            raise JobFailure("UPSTREAM_AI_FAILURE", "The attachment could not be read for extraction.") from None
    candidates = extract_candidates(source, settings)
    with database_engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT symbol, name, instrument_type::text AS kind FROM instruments
            UNION ALL SELECT fund_id, name, 'fund' FROM fund_schemes
            ORDER BY 1
        """)).all()
        output, artifacts = assemble(connection, kind, source, locations, candidates, [Instrument(*row) for row in rows], job_input)
    return {"output": output, "claim_artifacts": artifacts}


async def analyze_claim(database_engine, job_input, *, settings, session_id):
    return await to_thread(_analyze, database_engine, job_input, settings, session_id)
