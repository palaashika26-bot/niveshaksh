import json
import logging
import sys
from datetime import UTC, datetime
from time import perf_counter

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint
from ulid import ULID

from .errors import internal_error


logger = logging.getLogger("niveshaksh.requests")
REQUEST_ID_HEADER = "X-Request-ID"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC)
                .isoformat()
                .replace("+00:00", "Z"),
                "level": record.levelname,
                "event": record.getMessage(),
                **record.request_fields,
            }
        )


def configure_request_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.handlers = [handler]
    logger.setLevel(level)
    logger.propagate = False

    # The default Uvicorn access log includes the raw URL and query string.
    logging.getLogger("uvicorn.access").disabled = True


async def log_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request.state.request_id = f"req_{ULID()}"
    started_at = perf_counter()
    fields = {"request_id": request.state.request_id, "method": request.method}
    try:
        response = await call_next(request)
    except Exception as exception:
        fields["exception_type"] = type(exception).__name__
        response = internal_error(request)

    response.headers[REQUEST_ID_HEADER] = request.state.request_id
    fields.update(
        route=getattr(request.scope.get("route"), "path", None),
        status=response.status_code,
        duration_ms=round((perf_counter() - started_at) * 1000, 2),
    )
    logger.log(
        logging.ERROR if response.status_code >= 500 else logging.INFO,
        "request_completed",
        extra={"request_fields": fields},
    )
    return response
