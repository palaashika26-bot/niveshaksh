from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from . import analysis_routes, read_routes
from .config import Settings
from .database import create_database_engine
from .errors import http_error, validation_error
from .rate_limits import RequestLimits, limit_requests
from .request_logging import REQUEST_ID_HEADER, configure_request_logging, log_request
from .responses import errors
from .sessions import SessionCookies
from .uploads import UploadBodyLimit


API_VERSION = "1.0.0"
api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(read_routes.router)
api_v1.include_router(analysis_routes.router)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["niveshaksh-api"] = "niveshaksh-api"
    version: str = API_VERSION


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        configure_request_logging(settings.log_level)
        try:
            yield
        finally:
            if application.state.database_engine is not None:
                application.state.database_engine.dispose()

    application = FastAPI(title=settings.app_name, version=API_VERSION, lifespan=lifespan)
    application.state.settings = settings
    application.state.session_cookies = SessionCookies(settings)
    application.state.request_limits = RequestLimits()
    application.state.database_engine = create_database_engine(settings) if settings.database_url else None
    application.add_exception_handler(HTTPException, http_error)
    application.add_exception_handler(RequestValidationError, validation_error)
    application.add_middleware(UploadBodyLimit, max_file_bytes=settings.max_upload_bytes)
    application.middleware("http")(limit_requests)
    application.middleware("http")(log_request)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=[REQUEST_ID_HEADER, "Retry-After"],
    )

    @application.get("/health", responses=errors(500))
    async def health() -> HealthResponse:
        return HealthResponse()

    application.include_router(api_v1)
    return application


app = create_app()
