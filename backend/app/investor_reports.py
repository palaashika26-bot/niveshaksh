"""Compose and render shareable reports from owned, completed analysis snapshots."""

import json
import re
from asyncio import to_thread
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from html import escape
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import select

from .api_models import JobStatus
from .jobs import JobFailure, analysis_results, reports


HEADINGS = {
    "summary": "Summary", "claim_assessment": "Claim assessment", "historical_performance": "Historical performance",
    "risk": "Risk", "limitations": "Limitations", "sources": "Sources and next checks",
}
UNITS = {"INR_crore": "INR crore", "INR_per_share": "INR per share", "INR_lakh": "INR lakh", "INR_million": "INR million"}
METRICS = {"revenue": "Revenue", "net_income": "Net income", "eps_basic": "Basic earnings per share"}
VERDICTS = {"SUPPORTED", "CONTRADICTED", "INCONCLUSIVE"}
RISK = {
    "ann_volatility": ("annualised volatility", True), "max_drawdown": ("maximum peak-to-trough drawdown", True),
    "var_95_1d_historical": ("historical one-day value at risk", True),
    "var_95_1d_parametric": ("parametric one-day value at risk", True),
    "sharpe": ("Sharpe ratio", False), "sharpe_rf0": ("Sharpe ratio at a zero risk-free rate", False),
    "beta": ("beta against the benchmark", False),
}
NUMBER = re.compile(r"(?<!\w)[+-]?\d[\d,]*(?:\.\d+)?%?")


def guard_failure():
    return JobFailure("INTERNAL_ERROR", "The report could not pass its numerical and evidence checks.")


def source_url(value):
    if not isinstance(value, str) or any(char.isspace() or ord(char) < 32 for char in value) or "\\" in value:
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme in {"http", "https"} and parsed.hostname and parsed.username is None and parsed.password is None:
            return value
    except ValueError:
        pass
    return None


def display_number(value, percent=False):
    if type(value) not in (int, float, Decimal):
        raise guard_failure()
    value = Decimal(str(value))
    if not value.is_finite():
        raise guard_failure()
    if percent:
        return f"{value * 100:,.2f}%"
    return f"{value:,.4f}".rstrip("0").rstrip(".")


@dataclass(frozen=True)
class Fact:
    id: str
    text: str
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Sentence:
    template: str
    facts: tuple[Fact, ...]

    def render(self):
        if NUMBER.search(self.template):
            raise guard_failure()
        return self.template.format(*(fact.text for fact in self.facts))


@dataclass(frozen=True)
class Analysis:
    id: UUID
    engine: str
    output: dict
    input_refs: dict

    def fact(self, field, text, evidence_refs=()):
        return Fact(f"{self.engine}.{self.id}.{field}", text, evidence_refs)

    @property
    def symbol(self):
        symbol = self.input_refs.get("instrument_symbol", "")
        if isinstance(symbol, str) and re.fullmatch(r"[A-Z0-9.^&_-]{1,32}", symbol):
            return self.fact("input_refs.instrument_symbol", symbol)
        return self.fact("input_refs.instrument_symbol", "the analysed instrument")


def filing_sources(analysis):
    sources = {}
    for item in analysis.output.get("evidence", []):
        try:
            document = str(UUID(item["document_id"]))
        except (ValueError, KeyError, TypeError):
            raise guard_failure() from None
        page, location, digest = item.get("page"), item.get("location"), item.get("sha256")
        if type(page) is int and page > 0:
            locator = f"p{page}"
            label = f"page {page}"
        elif page is None and isinstance(location, str) and "table" in location.lower():
            locator = "table-" + sha256(location.encode()).hexdigest()[:16]
            label = location
        else:
            raise guard_failure()
        url = source_url(item.get("source_url"))
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or not url or not item.get("line_item"):
            raise guard_failure()
        ref = f"document:{document}/{locator}"
        sources[ref] = ({"type": "filing", "document_id": document, "title": item["title"], "page": page,
                         "sha256": digest, "source_url": url}, label)
    return sources


def claim_sentences(analysis, citations):
    outcome = analysis.output.get("outcome") or {}
    if not outcome:
        return [], None
    verdict, metric = outcome.get("verdict"), outcome.get("metric")
    if verdict not in VERDICTS or metric not in METRICS:
        raise guard_failure()
    refs = tuple(citations)
    if verdict != "INCONCLUSIVE" and (not refs or outcome.get("filed_value") is None):
        raise guard_failure()
    prefix = "outcome."
    period = analysis.input_refs.get("period", {})
    dates = period_label(period)
    label = period.get("label")
    if isinstance(label, str) and re.fullmatch(r"Q[1-4] FY\d{2}", label):
        dates = f"{label} ({dates})"
    verdict_fact = analysis.fact(prefix + "verdict", verdict, refs)
    facts = (analysis.symbol, analysis.fact(prefix + "metric", METRICS[metric]),
             analysis.fact("input_refs.period", dates), verdict_fact)
    result = [Sentence("{} · {} during {}. The verification result was {}.", facts)]
    tolerance = outcome.get("tolerance") or {}
    unit = UNITS.get(outcome.get("claimed_unit") or tolerance.get("unit"))
    if not unit and metric == "eps_basic":
        unit = UNITS["INR_per_share"]
    if outcome.get("claimed_value") is not None and unit:
        claimed = analysis.fact(prefix + "claimed_value", f"{display_number(outcome['claimed_value'])} {unit}")
        result.append(Sentence("The submitted figure was {}.", (claimed,)))
    if verdict == "INCONCLUSIVE":
        result.append(Sentence("The stored evidence leaves this claim unresolved.", ()))
        for index, gap in enumerate(analysis.output.get("missing_data", [])):
            if gap.get("why"):
                result.append(Sentence("{}", (analysis.fact(f"missing_data.{index}.why", gap["why"]),)))
        return result, verdict
    if unit != UNITS["INR_per_share" if metric == "eps_basic" else "INR_crore"]:
        raise guard_failure()
    filed = analysis.fact(prefix + "filed_value", f"{display_number(outcome['filed_value'])} {unit}", refs)
    locator = analysis.fact("evidence.location", ", ".join(label for _, label in citations.values()), refs)
    result.append(Sentence("The compared filing figure was {} at {}.", (filed, locator)))
    basis = analysis.input_refs.get("basis")
    if basis in {"consolidated", "standalone"}:
        result.append(Sentence("The comparison used the {} accounting basis.", (analysis.fact("input_refs.basis", basis),)))
    if outcome.get("difference") is not None:
        change = analysis.fact(prefix + "difference", f"{display_number(outcome['difference'])} {unit}", refs)
        result.append(Sentence("The submitted figure minus the filed figure was {}.", (change,)))
    if tolerance.get("absolute") is not None and UNITS.get(tolerance.get("unit")):
        limit = analysis.fact(prefix + "tolerance.absolute", f"{display_number(tolerance['absolute'])} {UNITS[tolerance['unit']]}")
        result.append(Sentence("The comparison used an absolute tolerance of {}.", (limit,)))
    return result, verdict


def period_label(period):
    if period.get("start") is None or period.get("end") is None:
        return "the available source period"
    try:
        start, end = (date.fromisoformat(period[key]) for key in ("start", "end"))
    except (ValueError, TypeError):
        raise guard_failure() from None
    if end < start:
        raise guard_failure()
    return f"{start.isoformat()} through {end.isoformat()}"


def risk_sentences(analysis):
    output, metadata = analysis.output, analysis.input_refs
    values = output.get("metrics", {})
    period = analysis.fact("period", period_label(output.get("period", {})))
    is_index = metadata.get("instrument_symbol") == "^NSEI"
    benchmark_name = "NIFTY 50 price index" if metadata.get("benchmark_symbol") == "^NSEI" else "an unspecified benchmark"
    benchmark = analysis.fact("input_refs.benchmark_symbol", benchmark_name)
    basis = analysis.fact("return_basis", "price-index return" if is_index else "dividend-adjusted total return")
    has_period = bool(output.get("period", {}).get("start") and output.get("period", {}).get("end"))
    performance, risk = [], []
    if has_period and values.get("total_return") is not None:
        result = analysis.fact("metrics.total_return", display_number(values["total_return"], percent=True))
        performance.append(Sentence("{} recorded a {} of {} during {}. The benchmark was {}.",
                                    (analysis.symbol, basis, result, period, benchmark)))
    if has_period and values.get("benchmark_return") is not None:
        value = analysis.fact("metrics.benchmark_return", display_number(values["benchmark_return"], percent=True))
        performance.append(Sentence("The {} returned {} during the same period ({}).", (benchmark, value, period)))
    elif performance:
        performance.append(Sentence("The stored analysis did not supply a separate benchmark return.", ()))
    for key, (label, percent) in RISK.items():
        if has_period and values.get(key) is not None:
            value = analysis.fact(f"metrics.{key}", display_number(values[key], percent=percent))
            risk.append(Sentence(f"{{}} had {label} of {{}} during {{}}. The benchmark was {{}}.", (analysis.symbol, value, period, benchmark)))
    if has_period and values.get("sharpe") is not None and metadata.get("risk_free_rate") is not None:
        rate = analysis.fact("input_refs.risk_free_rate", display_number(metadata["risk_free_rate"], percent=True))
        risk.append(Sentence("The Sharpe calculation assumes an annual risk-free rate of {}.", (rate,)))
    if risk:
        risk.append(Sentence("These measures describe the observed sample. Losses in another period can differ.", ()))
    return performance, risk


def render_section(section_id, sentences, verdict=None):
    facts = [fact for sentence in sentences for fact in sentence.facts]
    result = {
        "id": section_id, "heading": HEADINGS[section_id], "body": "\n".join(sentence.render() for sentence in sentences),
        "facts_used": list(dict.fromkeys(fact.id for fact in facts)),
        "evidence_refs": list(dict.fromkeys(ref for fact in facts for ref in fact.evidence_refs)),
    }
    if verdict:
        result["verdict"] = verdict
    return result


def validate_report(sections, plan, citations):
    """Check exact fact bindings as well as numerical tokens within each sentence."""
    if len(sections) != len(plan):
        raise guard_failure()
    audit = []
    for section, (section_id, sentences, verdict) in zip(sections, plan, strict=True):
        if section != render_section(section_id, sentences, verdict):
            raise guard_failure()
        for sentence in sentences:
            expected = [token for fact in sentence.facts for token in NUMBER.findall(fact.text)]
            if sorted(NUMBER.findall(sentence.render())) != sorted(expected):
                raise guard_failure()
            for fact in sentence.facts:
                if any(ref not in citations for ref in fact.evidence_refs):
                    raise guard_failure()
                audit.append((fact.id, fact.text, fact.evidence_refs))
    return sha256(json.dumps(audit, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def build_report(analyses, section_ids):
    sections = {key: [] for key in HEADINGS}
    citations, sources, notes = {}, {}, {}
    verdicts = []
    for analysis in analyses:
        output = analysis.output
        for index, note in enumerate(output.get("limitations", [])):
            key = (note["id"], note["text"])
            notes.setdefault(key, analysis.fact(f"limitations.{index}", note["text"]))
        if analysis.engine == "E1":
            current = filing_sources(analysis)
            for ref, (item, locator) in current.items():
                if ref in citations and citations[ref] != item:
                    raise guard_failure()
                citations[ref] = item
                sources[ref] = item
                label = analysis.fact(f"evidence.{ref}", f"{item['title']} ({locator})", (ref,))
                sections["sources"].append(Sentence("Review the cited filing {}.", (label,)))
            assessment, verdict = claim_sentences(analysis, current)
            if verdict:
                verdicts.append(verdict)
                sections["summary"].append(assessment[0])
                sections["claim_assessment"].extend(assessment)
        elif analysis.engine == "E3":
            for index, item in enumerate(output.get("provenance", [])):
                key = (item["file"], item["tier"])
                if key not in sources:
                    sources[key] = {"type": "vendor_data", "tier": item["tier"], "file": item["file"]}
                    file = analysis.fact(f"provenance.{index}", f"{item['file']} (tier {item['tier']})")
                    sections["sources"].append(Sentence("Review the source series {}.", (file,)))
            performance, risk = risk_sentences(analysis)
            sections["summary"].extend(performance[:1] or risk[:1])
            sections["historical_performance"].extend(performance)
            sections["risk"].extend(risk)
        elif analysis.engine == "E2":
            indicators = output.get("risk_indicators", [])
            if "risk_indicators" in output:
                count = analysis.fact("risk_indicators.count", str(len(indicators)))
                statement = Sentence("The stored claim analysis recorded {} promotional language indicators.", (count,))
                sections["summary"].append(statement)
                sections["claim_assessment"].extend([statement, Sentence("Indicators describe the supplied wording. Registration and conduct require separate evidence.", ())])
        else:
            raise guard_failure()

    sections["limitations"] = [Sentence("{}", (fact,)) for fact in notes.values()]
    if sections["summary"] and notes:
        sections["summary"].append(sections["limitations"][0])
    verdict = verdicts[0] if len(verdicts) == 1 else None
    empty = {
        "summary": "The selected results contain no reportable findings.",
        "claim_assessment": "The selected results contain no claim assessment.",
        "historical_performance": "Historical performance is unavailable in the selected results.",
        "risk": "Risk metrics are unavailable in the selected results.",
        "limitations": "The selected results supply no additional limitations.",
        "sources": "The selected results supply no filing or series references.",
    }
    plan = [(key, sections[key] or [Sentence(empty[key], ())], verdict if key == "claim_assessment" else None)
            for key in section_ids]
    result = [render_section(*item) for item in plan]
    digest = validate_report(result, plan, citations)
    return {
        "sections": result, "sources": list(sources.values()), "limitations": [{"id": key, "text": text} for key, text in notes],
        "numeric_guard": {"checked": True, "violations": 0, "allowed_numbers_hash": digest},
    }


def load_analyses(connection, report_id, refs):
    ids = [UUID(ref["analysis_id"]) for ref in refs]
    table = analysis_results.c
    report = reports.c
    rows = connection.execute(
        select(table.id, table.engine, table.output, table.input_refs, report.analysis_refs)
        .join_from(analysis_results, reports, table.session_id == report.session_id)
        .where(report.id == report_id, report.status == JobStatus.RUNNING,
               table.id.in_(ids), table.status == JobStatus.SUCCEEDED)
    ).mappings().all()
    by_id = {row["id"]: row for row in rows}
    analyses = []
    for analysis_id, ref in zip(ids, refs, strict=True):
        row = by_id.get(analysis_id)
        if row is None or row["engine"] != ref["engine"] or row["analysis_refs"] != refs:
            raise JobFailure("VALIDATION_ERROR", "A report dependency is unavailable for this session.")
        if not isinstance(row["output"], dict) or not isinstance(row["input_refs"], dict):
            raise guard_failure()
        analyses.append(Analysis(analysis_id, row["engine"], row["output"], row["input_refs"]))
    return analyses


def _compose(database_engine, job_input):
    with database_engine.connect() as connection:
        analyses = load_analyses(connection, UUID(job_input["report_id"]), job_input["analysis_refs"])
    return build_report(analyses, job_input["sections"])


async def compose_report(database_engine, job_input):
    return await to_thread(_compose, database_engine, job_input)


def render_report_html(report):
    title = escape(report["title"])
    completed_at = report.get("completed_at")
    generated = f"<p>Generated on {escape(completed_at.date().isoformat())}.</p>" if completed_at else ""
    sections = "".join(
        f'<section><h2>{escape(section["heading"])}</h2>'
        + "".join(f"<p>{escape(line)}</p>" for line in section["body"].splitlines()) + "</section>"
        for section in report["sections"]
    )
    references = []
    for source in report["sources"]:
        if source["type"] == "filing":
            label = escape(source["title"])
            url = source_url(source.get("source_url"))
            if url:
                label = f'<a href="{escape(url, quote=True)}" rel="noreferrer">{label}</a>'
            page = f', page {source["page"]}' if source.get("page") is not None else ""
            digest = f' · SHA-256 {escape(source["sha256"][:12])}' if source.get("sha256") else ""
            references.append(f"<li>{label}{page}{digest}</li>")
        else:
            references.append(f'<li>{escape(source["file"])} · {escape(source["tier"])}</li>')
    sources = f'<section><h2>Source references</h2><ul>{"".join(references)}</ul></section>' if references else ""
    limitations = ""
    if report["limitations"] and not any(section["id"] == "limitations" for section in report["sections"]):
        items = "".join(f'<li>{escape(note["text"])}</li>' for note in report["limitations"])
        limitations = f"<section><h2>Limitations</h2><ul>{items}</ul></section>"
    disclaimers = "".join(f"<p>{escape(text)}</p>" for text in report["disclaimers"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{title}</title>
<style>
body{{margin:0;background:#f3f5f6;color:#15232e;font:1rem/1.6 system-ui,sans-serif}}
main{{max-width:46rem;margin:2rem auto;padding:clamp(1.25rem,5vw,3rem);background:#fff}}
h1,h2{{line-height:1.2}} h1{{margin-top:0}} h2{{font-size:1.2rem}}
section,footer{{border-top:1px solid #ccd4db;margin-top:1.5rem;padding-top:.4rem}}
a{{color:#14566b}} footer{{font-size:.9rem}} p,li,h1{{overflow-wrap:anywhere}}
@media print{{body{{background:#fff}}main{{margin:0;padding:0;max-width:none}}h2{{break-after:avoid}}}}
</style></head><body><main><h1>{title}</h1>{generated}{sections}{sources}{limitations}<footer>{disclaimers}</footer></main></body></html>"""
