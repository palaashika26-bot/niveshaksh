from collections import deque
from math import ceil
from time import monotonic

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from .errors import error_response


ANALYSIS_PATHS = frozenset({"/api/v1/verification/analyze", "/api/v1/claims/analyze", "/api/v1/risk/analyze"})
REPORT_PATH = "/api/v1/reports/generate"
RULES = {"read": (60, 60), "analysis": (10, 600), "report": (3, 600)}


class RequestLimits:
    """Sliding per-IP request limits for the MVP API process."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._cleanup_at = 0.0

    def retry_after(self, address: str, group: str, now: float) -> int | None:
        if now >= self._cleanup_at:
            self._hits = {key: times for key, times in self._hits.items()
                          if times[-1] > now - RULES[key[1]][1]}
            self._cleanup_at = now + 60

        limit, window = RULES[group]
        times = self._hits.setdefault((address, group), deque())
        while times and times[0] <= now - window:
            times.popleft()
        if len(times) >= limit:
            return max(1, ceil(times[0] + window - now))
        times.append(now)
        return None


async def limit_requests(request: Request, call_next: RequestResponseEndpoint) -> Response:
    path = request.url.path.rstrip("/")
    if request.method == "GET" and path.startswith("/api/v1/"):
        group = "read"
    elif request.method == "POST" and path in ANALYSIS_PATHS:
        group = "analysis"
    elif request.method == "POST" and path == REPORT_PATH:
        group = "report"
    else:
        return await call_next(request)

    address = request.client.host if request.client else "unknown"
    delay = request.app.state.request_limits.retry_after(address, group, monotonic())
    if delay is None:
        return await call_next(request)
    return error_response(
        request, 429, "RATE_LIMITED", "Too many requests. Wait before retrying.",
        headers={"Retry-After": str(delay)},
    )
