"""Versioned public error contract."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from data_platform.shared.kernel.errors import ErrorDetail


class ErrorEnvelope(BaseModel):
    """Safe machine-readable error returned at a public boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    producer: str = Field(min_length=1, max_length=64)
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
