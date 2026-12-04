from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.exc import ArgumentError, OperationalError

from .config import Settings
from .errors import ApiError


def create_database_engine(settings: Settings) -> Engine:
    """Create a lazy SQLAlchemy Core engine for the configured PostgreSQL database."""
    if settings.database_url is None or not settings.database_url.get_secret_value():
        raise ValueError("Set DATABASE_URL before connecting to PostgreSQL.")

    try:
        url = make_url(settings.database_url.get_secret_value())
    except (ArgumentError, ValueError):
        raise ValueError("DATABASE_URL must be a valid PostgreSQL URL.") from None

    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
        raise ValueError("DATABASE_URL must use PostgreSQL with psycopg 3.")

    return create_engine(
        url.set(drivername="postgresql+psycopg"),
        pool_pre_ping=True,
        hide_parameters=True,
    )


def get_database(request: Request) -> Iterator[Connection]:
    engine: Engine | None = request.app.state.database_engine
    if engine is None:
        raise ApiError(503, "DATA_UNAVAILABLE", "The database is unavailable.")
    try:
        with engine.begin() as connection:
            yield connection
    except OperationalError:
        raise ApiError(503, "DATA_UNAVAILABLE", "The database is unavailable.") from None


# End the transaction before sending HTTP 202 and starting a BackgroundTask.
DatabaseConnection = Annotated[Connection, Depends(get_database, scope="function")]
