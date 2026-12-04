"""Check a seeded, approved staging API with independent session cookie jars."""

import argparse
import json
from http.cookiejar import CookieJar
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, ProxyHandler, Request, build_opener


API = "/api/v1"
E1_INPUT = {
    "claim_text": "TCS reported consolidated revenue from operations of INR 73,188 crore in Q2 FY27.",
    "instrument_symbol": "TCS.NS", "metric": "revenue", "basis": "consolidated", "claimed_unit": "INR_crore",
    "claimed_value": 73188, "period": {"label": "Q2 FY27", "start": "2026-07-01", "end": "2026-09-30"},
}


class SmokeFailure(Exception):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, base):
        self.base = base
        self.opener = build_opener(ProxyHandler({}), NoRedirects(), HTTPCookieProcessor(CookieJar()))

    def request(self, path, body=None, *, status=200, html=False):
        check(path.startswith("/") and not path.startswith("//"), "API returned a nonlocal poll or render path.")
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "text/html" if html else "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=data, headers=headers)
        try:
            response = self.opener.open(request, timeout=20)
        except HTTPError as error:
            response = error
        except (URLError, TimeoutError, OSError):
            raise SmokeFailure(f"Could not reach the staging API at {path}.") from None
        with response:
            if response.status != status:
                try:
                    code = json.load(response).get("error", {}).get("code")
                except (TypeError, ValueError, AttributeError):
                    code = None
                suffix = f" ({code})" if code else ""
                raise SmokeFailure(f"{path} returned HTTP {response.status}{suffix}. Expected {status}.")
            if html:
                check(response.headers.get_content_type() == "text/html", "Report renderer did not return HTML.")
                return response.read().decode()
            return json.load(response)

    def poll(self, accepted):
        deadline = monotonic() + 120
        while monotonic() < deadline:
            data = self.request(accepted["poll_url"])["data"]
            if data["status"] == "succeeded":
                return data
            check(data["status"] in {"queued", "running"}, "Unexpected job state while polling.")
            sleep(2)
        raise SmokeFailure("Job was still pending after 120 seconds.")


def check(condition, failure):
    if not condition:
        raise SmokeFailure(failure)


def execute(base, claim_file):
    owner, other, anonymous = Client(base), Client(base), Client(base)
    health = anonymous.request("/health")
    status = anonymous.request(API + "/system/status")["data"]
    check(status["dataset"]["reconciliation_rows"] == 39, "The expected study seed is missing.")
    check(health["service"] == "niveshaksh-api", "The host did not identify as the Niveshaksh API.")
    for path in ("/instruments", "/instruments/TCS.NS", "/market/TCS.NS/history?limit=2",
                 "/market/TCS.NS/metrics", "/funds", "/funds/120716/nav?limit=2", "/funds/120716/metrics", "/anomalies?limit=2"):
        check("data" in anonymous.request(API + path), f"Missing envelope at {path}.")

    verification = owner.request(API + "/verification/analyze", E1_INPUT, status=202)["data"]
    data = owner.poll(verification)
    check(data["outcome"]["verdict"] == "SUPPORTED" and data["outcome"]["filed_value"] == 73188,
          "TCS revenue did not match the archived filing.")
    check(any(item["page"] == 8 and item["source_url"] for item in data["evidence"]), "TCS page 8 citation is missing.")
    rejected = anonymous.request(verification["poll_url"], status=401)
    check(rejected["error"]["code"] == "SESSION_REQUIRED", "Anonymous analysis poll did not require a session.")
    other.request(API + "/verification/analyze", {**E1_INPUT, "claimed_value": 73187}, status=202)
    rejected = other.request(verification["poll_url"], status=403)
    check(rejected["error"]["code"] == "NOT_OWNER", "The other session was not denied access.")
    print(f"E1 succeeded ({verification['analysis_id']}). Checked page 8 and session isolation.")

    invalid_claim = owner.request(API + "/claims/analyze", {"text": "too short"}, status=400)
    check(invalid_claim["error"]["code"] == "VALIDATION_ERROR", "Malformed E2 input was not rejected.")
    claims_poll = anonymous.request(API + "/claims/00000000-0000-4000-8000-000000000000", status=401)
    check(claims_poll["error"]["code"] == "SESSION_REQUIRED", "Anonymous E2 poll did not require a session.")
    e2_checked = False
    if claim_file:
        claim = owner.request(API + "/claims/analyze", {"text": claim_file.read_text(encoding="utf-8"), "input_type": "text"}, status=202)["data"]
        result = owner.poll(claim)
        check(result.get("numbers_checked"), "The approved E2 fixture did not produce a numerical check.")
        print(f"E2 succeeded ({claim['analysis_id']}). Checked downstream numerical routing.")
        e2_checked = True
    else:
        print("E2 live check pending. Supply an approved numerical-claim fixture to exercise the configured provider.")

    risk = owner.request(API + "/risk/analyze", {"instrument_symbol": "TCS.NS", "include": ["returns", "drawdown"]}, status=202)["data"]
    risk_data = owner.poll(risk)
    check(risk_data["period"]["n_returns"] == 247 and round(risk_data["metrics"]["total_return"] * 100, 2) == -12.98,
          "TCS historical total return did not match the archived display values.")
    short = owner.request(API + "/risk/analyze", {"instrument_symbol": "TCS.NS", "from": "2026-11-20"}, status=422)
    check(short["error"]["code"] == "VALIDATION_ERROR", "Insufficient returns should be a validation error.")
    print(f"E3 succeeded ({risk['analysis_id']}). Checked the signed return and short-window rejection.")

    refs = [{"engine": "E1", "analysis_id": verification["analysis_id"]}, {"engine": "E3", "analysis_id": risk["analysis_id"]}]
    forbidden = other.request(API + "/reports/generate", {"analysis_refs": refs}, status=403)
    check(forbidden["error"]["code"] == "NOT_OWNER", "Report generation accepted foreign analyses.")
    accepted = owner.request(API + "/reports/generate", {"analysis_refs": refs}, status=202)["data"]
    report = owner.poll(accepted)
    html = anonymous.request(report["render_url"], html=True)
    check("-12.98%" in html and "page 8" in html and "@media print" in html, "Shared HTML lost the signed return or citation.")
    check(report["numeric_guard"] == {"checked": True, "violations": 0}, "Report guard did not pass.")
    print(f"E4 succeeded ({accepted['report_id']}). Checked foreign inputs and anonymous HTML access.")
    return 0 if e2_checked else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Approved seeded staging API origin")
    parser.add_argument("--approved-e2-text", type=Path, help="A rights-cleared UTF-8 excerpt with an expected numerical check")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    try:
        origin = urlsplit(base)
    except ValueError:
        parser.error("Use a valid API origin.")
    localhost = origin.hostname in {"localhost", "127.0.0.1", "::1"}
    if not origin.hostname or origin.username or origin.password or origin.path or origin.query or origin.fragment or (
        origin.scheme != "https" and not (origin.scheme == "http" and localhost)
    ):
        parser.error("Use an HTTPS API origin, or HTTP on localhost for local staging.")
    try:
        return execute(base, args.approved_e2_text)
    except (SmokeFailure, KeyError, TypeError, ValueError, OSError) as error:
        print(error if isinstance(error, SmokeFailure) else "The smoke check received an unexpected reply or unreadable fixture.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
