"""Reference-only structured-processing worker envelope."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import field_validator

from data_platform.layer2.contracts.v1.common import StrictLayer2V1Contract


class Layer2StructuredProcessingTaskV1(StrictLayer2V1Contract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    operation: Literal["structured_processing"] = "structured_processing"
    tenant_id: str
    run_id: UUID
    command_id: UUID
    correlation_id: UUID
    route: Literal["STRUCTURED_EXTRACTION"] = "STRUCTURED_EXTRACTION"
    published_at: datetime

    @field_validator("published_at")
    @classmethod
    def published_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at must be timezone-aware")
        return value.astimezone(UTC)
