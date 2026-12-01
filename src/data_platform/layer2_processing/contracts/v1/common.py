"""Narrow technical primitives shared across Layer 2 module boundaries."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
OrganizationId = Annotated[str, Field(min_length=1, max_length=64)]
ContractName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]{2,127}$")]


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ContractVersionV1(StrictContract):
    name: ContractName
    version: Literal["1.0"] = "1.0"


class CorrelationContextV1(StrictContract):
    correlation_id: UUID
    causation_id: UUID | None = None


class ProcessingContextV1(StrictContract):
    """Organization/execution scope shared by stage requests, not workflow state."""

    organization_id: OrganizationId
    execution_id: UUID
    requested_at: datetime
    correlation: CorrelationContextV1

    @field_validator("requested_at")
    @classmethod
    def requested_at_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("requested_at must be timezone-aware")
        return value.astimezone(UTC)


__all__ = [
    "ContractName",
    "ContractVersionV1",
    "CorrelationContextV1",
    "OrganizationId",
    "ProcessingContextV1",
    "Sha256",
    "StrictContract",
]
