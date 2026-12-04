import json
from io import BytesIO
from subprocess import CompletedProcess, TimeoutExpired
from time import monotonic
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from app import claim_extraction as extraction
from app.config import Settings
from app.jobs import JobFailure


def test_openrouter_requires_an_exact_source_span_and_strict_routing(monkeypatch):
    source = "Review ₹5 crore in revenue."
    candidate = {"quote": "₹5 crore", "start": 7, "end": 15, "category": "financial_figure"}

    def open_request(request, timeout):
        assert request.full_url == extraction.OPENROUTER_ENDPOINT and timeout == 25
        assert request.get_header("Authorization") == "Bearer test-key"
        body = json.loads(request.data)
        assert body["provider"] == {"require_parameters": True, "data_collection": "deny", "zdr": True}
        assert body["response_format"]["json_schema"]["strict"] is True
        assert body["messages"][-1]["content"] == source and "tools" not in body
        reply = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"claims": [candidate]})}}]}
        return BytesIO(json.dumps(reply).encode())

    monkeypatch.setattr(extraction, "build_opener", lambda *handlers: SimpleNamespace(open=open_request))
    settings = Settings(llm_api_key="test-key", llm_model="test-structured-model", _env_file=None)
    assert extraction.extract_candidates(source, settings)[0].quote == candidate["quote"]
    candidate.update(start=8, end=16)
    grounded = extraction.extract_candidates(source, settings)[0]
    assert (grounded.start, grounded.end) == (7, 15)
    source = f"{source} {candidate['quote']}"
    with pytest.raises(JobFailure) as failure:
        extraction.extract_candidates(source, settings)
    assert "unambiguously" in failure.value.user_message
    candidate["quote"] = "₹6 crore"
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE"):
        extraction.extract_candidates(source, settings)


def test_missing_key_returns_a_clean_error_before_creating_a_transport(monkeypatch):
    def unexpected(*args):
        pytest.fail("An unconfigured adapter must not create a transport")

    monkeypatch.setattr(extraction, "build_opener", unexpected)
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE"):
        extraction.extract_candidates("Revenue was mentioned.", Settings(llm_api_key=None, llm_model="", _env_file=None))


def test_openrouter_http_failure_surfaces_status_without_provider_body(monkeypatch):
    payload = BytesIO(b"Private provider response")

    def reject_request(request, timeout):
        raise HTTPError(request.full_url, 429, "Too Many Requests", {}, payload)

    monkeypatch.setattr(extraction, "build_opener", lambda *handlers: SimpleNamespace(open=reject_request))
    settings = Settings(llm_api_key="test-key", llm_model="test-structured-model", _env_file=None)
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE") as failure:
        extraction.extract_candidates("Revenue was mentioned.", settings)
    assert failure.value.user_message == "OpenRouter rejected the extraction request (HTTP 429)."
    assert payload.closed


def test_ollama_uses_local_schema_and_validates_grounding(monkeypatch):
    source = "TCS reported consolidated revenue of INR 73,188 crore in Q2 FY27."
    candidate = {"quote": source, "start": 1, "end": len(source) + 1, "category": "financial_figure"}
    settings = Settings(llm_provider="ollama", llm_model="qwen3:4b-instruct-2507-q4_K_M", _env_file=None)

    def open_request(request, timeout):
        assert request.full_url == "http://127.0.0.1:11434/api/chat" and timeout == 40
        assert request.get_header("Authorization") is None
        body = json.loads(request.data)
        assert body["format"] == extraction.CandidateList.model_json_schema()
        assert body["messages"][-1]["content"] == source
        assert body["stream"] is False and body["options"]["seed"] == 42
        assert "provider" not in body
        return BytesIO(json.dumps({
            "done": True, "done_reason": "stop", "message": {"content": json.dumps({"claims": [candidate]})},
        }).encode())

    monkeypatch.setattr(extraction, "build_opener", lambda *handlers: SimpleNamespace(open=open_request))
    claim = extraction.extract_candidates(source, settings)[0]
    assert (claim.quote, claim.start, claim.end) == (source, 0, len(source))
    candidate["quote"] = source.replace("73,188", "73,189")
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE"):
        extraction.extract_candidates(source, settings)
    assert not settings.model_copy(update={"app_env": "production"}).claim_provider_configured


def test_ocr_preserves_page_lines_and_flags_uncertain_numbers(monkeypatch):
    tsv = ("level\tblock_num\tpar_num\tline_num\tconf\ttext\n"
           "5\t1\t1\t1\t96\tRevenue\n5\t1\t1\t1\t73\t73188\n"
           "5\t1\t1\t2\t95\tcrore\n").encode()

    def run_ocr(argv, **kwargs):
        assert argv == ["tesseract", "stdin", "stdout", "-l", "eng+hin", "tsv"]
        assert kwargs["input"] == b"fixture" and 0 < kwargs["timeout"] <= 15
        return CompletedProcess(argv, 0, stdout=tsv)

    monkeypatch.setattr(extraction, "run", run_ocr)
    settings = Settings(tesseract_executable="tesseract", ocr_languages="eng+hin", _env_file=None)
    found = extraction.recognize_page(b"fixture", 3, monotonic() + 5, settings)
    assert found == extraction.TextPage(3, "Revenue 73188\ncrore", "ocr", True)

    def timeout(*args, **kwargs):
        raise TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(extraction, "run", timeout)
    with pytest.raises(JobFailure, match="UPSTREAM_AI_FAILURE"):
        extraction.recognize_page(b"fixture", 3, monotonic() + 5, settings)


def test_pdf_adapter_uses_selectable_text_and_sends_a_scan_to_local_ocr(monkeypatch):
    text = "Selectable text with a complete financial statement and a source description."
    first = SimpleNamespace(get_text=lambda **_: text)
    scanned = SimpleNamespace(get_text=lambda **_: "", rect=SimpleNamespace(width=600, height=800),
                              get_pixmap=lambda **_: SimpleNamespace(tobytes=lambda _: b"rendered page"))

    class Pdf:
        needs_pass = False
        page_count = 2

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def __iter__(self):
            return iter((first, scanned))

    monkeypatch.setattr(extraction.pymupdf, "open", lambda **_: Pdf())

    def read_scan(png, page, deadline, settings):
        assert png == b"rendered page" and page == 2
        return extraction.TextPage(2, "Scanned page result", "ocr")

    monkeypatch.setattr(extraction, "recognize_page", read_scan)
    pages = extraction.extract_pages("pdf", b"fixture", Settings(_env_file=None))
    assert pages == [extraction.TextPage(1, text, "pymupdf"), extraction.TextPage(2, "Scanned page result", "ocr")]
