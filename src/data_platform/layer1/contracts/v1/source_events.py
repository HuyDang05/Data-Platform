"""Reviewed M01 lifecycle and revoke coordination contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceLifecycleEventV1(StrictEvent):
    schema_version: Literal["1.0"] = "1.0"
    event_id: UUID
    event_type: Literal[
        "SOURCE_CREATED",
        "CONFIG_VERSION_CREATED",
        "SOURCE_METADATA_UPDATED",
        "SOURCE_PUBLISHED",
        "SOURCE_DISABLED",
        "SOURCE_ARCHIVED",
    ]
    source_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    config_version_id: UUID | None = None
    aggregate_version: int = Field(ge=1)
    request_id: UUID
    correlation_id: UUID
    causation_id: UUID | None = None
    occurred_at: datetime
    data: dict[str, Any]


class ReferenceRevokeRequestedV1(StrictEvent):
    schema_version: Literal["1.0"] = "1.0"
    intent_id: UUID
    source_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    config_version_id: UUID | None = None
    reason_code: Literal["SOURCE_DISABLED", "SOURCE_ARCHIVED", "CONFIG_SUPERSEDED"]
    requested_by: str = Field(min_length=1, max_length=128)
    request_id: UUID
    correlation_id: UUID
    occurred_at: datetime


class ReferenceRevokeOutcomeV1(StrictEvent):
    schema_version: Literal["1.0"] = "1.0"
    outcome_id: UUID
    intent_id: UUID
    source_id: UUID
    status: Literal["ACCEPTED", "REVOKED", "FAILED"]
    error_code: str | None = Field(default=None, max_length=64)
    correlation_id: UUID
    occurred_at: datetime
