from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Generic, Literal, TypeVar
from unicodedata import category, normalize
from uuid import UUID

from fastapi import Depends, Query, Request
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, JsonValue

from .errors import ApiError


METHODOLOGY_VERSION = "niv-1.0.0"
AnalysisEngine = Literal["E1", "E2", "E3"]
Data = TypeVar("Data")


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ApiMeta(BaseModel):
    request_id: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    methodology_version: str = METHODOLOGY_VERSION
    disclaimers: list[str] = Field(default_factory=list)


class ApiEnvelope(BaseModel, Generic[Data]):
    data: Data
    meta: ApiMeta


def clean_text(value: object) -> object:
    """Normalise line endings and Unicode, drop control characters and trim."""
    if not isinstance(value, str):
        return value
    value = normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    return "".join(char for char in value if char in "\n\t" or category(char) != "Cc").strip()


CleanText = Annotated[str, BeforeValidator(clean_text)]


class SourceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["social_media", "messaging_app", "video", "news", "company_release", "other"] | None = None
    declared_date: date | None = None


class ClaimTextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_type: Literal["text"] = "text"
    text: Annotated[CleanText, Field(min_length=20, max_length=20_000)]
    source_context: SourceContext | None = None
    verify_numbers: bool = True


class ReportAnalysisRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: AnalysisEngine
    analysis_id: UUID


class NumericGuardResult(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    checked: Literal[True]
    violations: Literal[0]
    allowed_numbers_hash: str | None = None


class ReportOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[dict[str, JsonValue]] = Field(min_length=1)
    sources: list[dict[str, JsonValue]]
    limitations: list[dict[str, JsonValue]]
    numeric_guard: NumericGuardResult


DATASET_START = date(2025, 11, 26)
DATASET_END = date(2026, 11, 26)
NOT_ADVICE = "Educational information only. Not investment advice."
HISTORICAL = "Historical figures describe a single past period and do not predict future outcomes."
CONTENT_ONLY = (
    "This tool analyses content. It does not determine whether any person or entity "
    "has committed fraud or violated the law."
)
UNEXPLAINED = "Unexplained means no event data was collected, not that no cause exists."


def envelope(request: Request, data: object, *disclaimers: str) -> dict:
    # PostgreSQL numeric arrives as Decimal; the contract sends numbers, never strings.
    data = jsonable_encoder(data, custom_encoder={Decimal: float})
    return {"data": data, "meta": ApiMeta(request_id=request.state.request_id, disclaimers=list(disclaimers))}


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date


def date_range(
    start: Annotated[date, Query(alias="from")] = DATASET_START,
    end: Annotated[date, Query(alias="to")] = DATASET_END,
) -> DateRange:
    return check_range(start, end)


def check_range(start: date, end: date) -> DateRange:
    if start > end or start < DATASET_START or end > DATASET_END:
        raise ApiError(
            400, "INVALID_DATE_RANGE",
            f"Use dates from {DATASET_START} to {DATASET_END} with 'from' on or before 'to'.",
        )
    return DateRange(start, end)


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int


def page(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page:
    return Page(limit, offset)


DateRangeQuery = Annotated[DateRange, Depends(date_range)]
PageQuery = Annotated[Page, Depends(page)]
