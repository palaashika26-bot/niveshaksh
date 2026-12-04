import hmac
from secrets import token_bytes
from time import time
from uuid import UUID, uuid4

from fastapi import Request, Response

from .config import Settings
from .errors import ApiError


COOKIE_NAME = "client_session"


class SessionCookies:
    def __init__(self, settings: Settings):
        configured_key = settings.session_signing_key
        key = configured_key.get_secret_value().encode("utf-8") if configured_key else b""
        self.secure = settings.app_env != "development"
        if len(key) < 32 and (key or self.secure):
            raise ValueError("SESSION_SIGNING_KEY must contain at least 32 bytes.")
        self._key = key or token_bytes(32)
        self.max_age = settings.session_max_age_seconds

    def _signature(self, payload: str) -> str:
        return hmac.digest(self._key, payload.encode("ascii"), "sha256").hex()

    def read(self, token: str | None) -> UUID | None:
        if not token or len(token) > 128 or not token.isascii():
            return None

        payload, separator, signature = token.rpartition(".")
        if not separator or not hmac.compare_digest(self._signature(payload), signature):
            return None

        session_id, separator, expires = payload.partition(".")
        if not separator or not expires.isdecimal() or int(expires) <= int(time()):
            return None
        try:
            return UUID(session_id)
        except ValueError:
            return None

    def issue(self, response: Response) -> UUID:
        session_id = uuid4()
        expires = int(time()) + self.max_age
        payload = f"{session_id}.{expires}"
        response.set_cookie(
            COOKIE_NAME,
            f"{payload}.{self._signature(payload)}",
            max_age=self.max_age,
            path="/api/v1",
            secure=self.secure,
            httponly=True,
            samesite="lax",
        )
        return session_id


async def get_or_create_session(request: Request, response: Response) -> UUID:
    cookies: SessionCookies = request.app.state.session_cookies
    response.headers["Cache-Control"] = "private, no-store"
    session_id = cookies.read(request.cookies.get(COOKIE_NAME))
    if session_id is None:
        return cookies.issue(response)
    return session_id


async def require_session(request: Request, response: Response) -> UUID:
    cookies: SessionCookies = request.app.state.session_cookies
    session_id = cookies.read(request.cookies.get(COOKIE_NAME))
    if session_id is None:
        raise ApiError(401, "SESSION_REQUIRED", "An active anonymous session is required.")
    response.headers["Cache-Control"] = "private, no-store"
    return session_id


def require_owner(session_id: UUID, owner_id: UUID) -> None:
    """Require the same UUID as the owner loaded from the database."""
    if session_id != owner_id:
        raise ApiError(403, "NOT_OWNER", "This resource belongs to another session.")
