"""Strict primitives shared by the L4-M01 V1 boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

Identifier = Annotated[str, Field(min_length=1, max_length=512)]
OrganizationId = Annotated[str, Field(min_length=1, max_length=64)]
Purpose = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Z][A-Z0-9_]*$")]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
SafeCode = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{1,63}$")]


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class UtcContract(StrictContract):
    @staticmethod
    def require_utc(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(UTC)


class TraceContextV1(UtcContract):
    request_id: str
    correlation_id: str
    deadline: datetime

    @field_validator("deadline")
    @classmethod
    def deadline_is_utc(cls, value: datetime) -> datetime:
        return cls.require_utc(value)


__all__ = [
    "Identifier",
    "OrganizationId",
    "Purpose",
    "SafeCode",
    "Sha256",
    "StrictContract",
    "TraceContextV1",
    "UtcContract",
]
