from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rate_limits import RequestLimits
from app.sessions import get_or_create_session, require_session


def test_rate_limit_uses_independent_sliding_windows():
    limiter = RequestLimits()
    for _ in range(10):
        assert limiter.retry_after("owner", "analysis", 0) is None
    assert limiter.retry_after("owner", "analysis", 1) == 599
    assert limiter.retry_after("other", "analysis", 1) is None
    assert limiter.retry_after("owner", "report", 1) is None
    assert limiter.retry_after("owner", "analysis", 600) is None


def test_rate_limit_error_uses_contract_and_cors_headers():
    app = create_app(Settings(_env_file=None))
    with TestClient(app) as client:
        for _ in range(60):
            client.get("/api/v1/system/status")
        origin = "http://localhost:3000"
        response = client.get("/api/v1/system/status", headers={"Origin": origin})
        assert response.status_code == 429
        assert int(response.headers["Retry-After"]) > 0
        assert response.headers["Access-Control-Allow-Origin"] == origin
        assert "retry-after" in response.headers["Access-Control-Expose-Headers"].lower()
        error = response.json()["error"]
        assert error["code"] == "RATE_LIMITED"
        assert error["request_id"] == response.headers["X-Request-ID"]
        assert client.get("/health").status_code == 200


def test_openapi_exposes_typed_mvp_responses_and_upload_variants():
    spec = create_app(Settings(_env_file=None)).openapi()
    assert len(spec["paths"]) == 18
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            success = "202" if method == "post" else "200"
            schema = operation["responses"][success]["content"]["application/json"]["schema"]
            assert "$ref" in schema, (method, path, schema)
            for status, response in operation["responses"].items():
                if status.startswith(("4", "5")):
                    assert response["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorEnvelope")
    claim = spec["paths"]["/api/v1/claims/analyze"]["post"]
    assert set(claim["requestBody"]["content"]) == {"application/json", "multipart/form-data"}
    report = spec["paths"]["/api/v1/reports/{report_id}"]["get"]
    assert set(report["responses"]["200"]["content"]) == {"application/json", "text/html"}


def test_staging_cookie_survives_app_restart_and_cors_uses_approved_origin():
    frontend = "https://app.staging.example"
    api = "https://api.staging.example"
    settings = Settings(app_env="production", session_signing_key="test-signing-key-for-staging-validation-only",
                        backend_cors_origins=[frontend], database_url=None, _env_file=None)

    def staging_app():
        app = create_app(settings)

        @app.post("/api/v1/session-test")
        def bootstrap(session_id: Annotated[UUID, Depends(get_or_create_session)]):
            return {"session": str(session_id)}

        @app.get("/api/v1/session-test")
        def poll(session_id: Annotated[UUID, Depends(require_session)]):
            return {"session": str(session_id)}

        return app

    with TestClient(staging_app(), base_url=api) as owner:
        started = owner.post("/api/v1/session-test", headers={"Origin": frontend})
        assert started.status_code == 200 and started.headers["Access-Control-Allow-Origin"] == frontend
        assert started.headers["Access-Control-Allow-Credentials"] == "true"
        assert {"httponly", "secure", "samesite=lax", "path=/api/v1"} <= {
            part.strip().lower() for part in started.headers["Set-Cookie"].split(";")
        }
        assert started.headers["Cache-Control"] == "private, no-store"
        with TestClient(staging_app(), base_url=api, cookies=owner.cookies) as restarted:
            assert restarted.get("/api/v1/session-test").json() == started.json()
        with TestClient(staging_app(), base_url=api) as other:
            rejected = other.get("/api/v1/session-test", headers={"Origin": "https://other.example"})
            assert rejected.status_code == 401 and rejected.json()["error"]["code"] == "SESSION_REQUIRED"
            assert "Access-Control-Allow-Origin" not in rejected.headers
