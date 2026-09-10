"""Versioned request and trace context contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RequestContext(BaseModel):
    """Validated identity and trace context crossing a process boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    producer: str = Field(min_length=1, max_length=64)
    environment_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    tenant_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    actor_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    correlation_id: UUID
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)
