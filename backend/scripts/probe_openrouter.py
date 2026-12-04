"""Check the container's OpenRouter key and claim routing with a public fixture."""

import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from app import claim_extraction as extraction
from app.config import Settings
from app.jobs import JobFailure


PUBLIC_CLAIM = "TCS reported consolidated revenue of INR 73,188 crore in Q2 FY27."


def main() -> None:
    settings = Settings(_env_file=None)
    if settings.llm_provider != "openrouter":
        raise SystemExit("The API container is not configured to use OpenRouter.")
    key = settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key else ""
    if not key:
        raise SystemExit("The API container has no OpenRouter key.")

    print(f"Running model: {settings.llm_model}", flush=True)
    opener = build_opener(ProxyHandler({}), extraction.NoRedirects())
    open_request = opener.open

    def show_error(request, timeout):
        try:
            return open_request(request, timeout=timeout)
        except HTTPError as error:
            try:
                message = json.loads(error.read(8192))["error"]["message"]
            except (ValueError, TypeError, KeyError):
                message = "No error details were available."
            print(f"OpenRouter HTTP {error.code}: {str(message).replace(key, '[redacted]')}", flush=True)
            error.close()
            raise

    key_request = Request("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"})
    try:
        with show_error(key_request, timeout=10):
            print("OpenRouter accepted the key.", flush=True)
        with patch.object(opener, "open", show_error), patch.object(extraction, "build_opener", return_value=opener):
            claims = extraction.extract_candidates(PUBLIC_CLAIM, settings)
    except HTTPError:
        raise SystemExit(1) from None
    except (URLError, TimeoutError, OSError):
        raise SystemExit("Could not reach OpenRouter from the API container.") from None
    except JobFailure as error:
        raise SystemExit(error.user_message) from None

    print(f"Grounded claims: {len(claims)}")
    if not claims:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
