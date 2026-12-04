from collections.abc import Mapping
from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ApiError(HTTPException):
    def __init__(self, status: int, code: str, message: str, *,
                 details: list[dict[str, str]] | None = None,
                 headers: Mapping[str, str] | None = None):
        super().__init__(status_code=status, detail=message, headers=headers)
        self.code = code
        self.details = details


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    details: list[dict[str, str]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
                "request_id": request.state.request_id,
            }
        },
        headers=headers,
    )


async def validation_error(request: Request, exception: RequestValidationError) -> JSONResponse:
    details = []
    for item in exception.errors():
        location = item["loc"]
        field = ".".join(map(str, location[1:])) or str(next(iter(location), "request"))
        issue = "is required" if item["type"] == "missing" else "has an invalid value"
        details.append({"field": field, "issue": issue})
    return error_response(
        request, 400, "VALIDATION_ERROR", "The request contains invalid fields.", details=details
    )


async def http_error(request: Request, exception: HTTPException) -> JSONResponse:
    status = exception.status_code
    if isinstance(exception, ApiError):
        return error_response(
            request, status, exception.code, exception.detail,
            details=exception.details, headers=exception.headers,
        )
    if status == 500:
        return internal_error(request)
    if status == 400:
        return error_response(
            request, status, "VALIDATION_ERROR", "The request is invalid.", headers=exception.headers
        )

    standard = HTTPStatus(status)
    return error_response(
        request, status, standard.name, f"{standard.phrase}.", headers=exception.headers
    )


def internal_error(request: Request) -> JSONResponse:
    return error_response(request, 500, "INTERNAL_ERROR", "An unexpected error occurred.")
