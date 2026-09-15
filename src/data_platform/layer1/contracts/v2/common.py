"""Closed common fields shared by all Layer 1 v2 contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from data_platform.shared.kernel.errors import ErrorDetail


class StrictLayer1V2Contract(BaseModel):
    """Immutable contract base preventing accidental wire-shape expansion."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class PageRequest(StrictLayer1V2Contract):
    limit: int = Field(default=100, ge=1, le=200)
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)


class PageInfo(StrictLayer1V2Contract):
    next_cursor: str | None = Field(default=None, min_length=1, max_length=2048)


class V2ErrorEnvelope(StrictLayer1V2Contract):
    schema_version: Literal["2.0"] = "2.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,63}$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool
    timestamp: datetime
    correlation_id: UUID
    details: dict[str, ErrorDetail] | None = None

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)
