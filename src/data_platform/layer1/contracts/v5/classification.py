"""v5 semantic-classification HTTP and Layer1OperationTaskV3 queue contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.contracts.v5.common import StrictLayer1V5Contract
from data_platform.layer1.domain.classification import ClassificationMode, ClassificationStage

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_IDEMPOTENCY_PATTERN = r"^[A-Za-z0-9._:-]+$"
_SHA256_PATTERN = r"^[a-f0-9]{64}$"

OperationStateName = Literal[
    "queued",
    "starting",
    "running",
    "succeeded",
    "partial_success",
    "failed",
    "cancel_requested",
    "cancelled",
    "timed_out",
]


class StartClassificationRequest(StrictLayer1V5Contract):
    schema_version: Literal["5.0"] = "5.0"
    asset_version: int = Field(ge=1)
    classification_mode: ClassificationMode
    policy_version: str = Field(
        default="classification-policy-f005-v1",
        min_length=1,
        max_length=128,
    )
    context_package_id: UUID | None = None


class ClassificationRunAccepted(StrictLayer1V5Contract):
    schema_version: Literal["5.0"] = "5.0"
    run_id: UUID
    reused: bool
    stage: ClassificationStage


class ClassificationRunResponse(StrictLayer1V5Contract):
    schema_version: Literal["5.0"] = "5.0"
    run_id: UUID
    tenant_id: str
    asset_id: UUID
    asset_version: int = Field(ge=1)
    classification_mode: ClassificationMode
    effective_mode: ClassificationMode
    degraded_execution: bool
    stage: ClassificationStage
    input_fingerprint: str = Field(pattern=_SHA256_PATTERN)
    policy_version: str
    operation_state: OperationStateName
    error_code: str | None = None
    proposal_id: UUID | None = None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


class Layer1OperationTaskV3(StrictLayer1V5Contract):
    schema_version: Literal["3.0"]
    producer: Literal["data-platform-api"]
    operation: Literal["classify_asset"]
    run_id: UUID
    source_id: UUID
    asset_id: UUID
    asset_version: int = Field(ge=1)
    classification_mode: ClassificationMode
    classification_policy_version: str = Field(min_length=1, max_length=128)
    context_package_id: UUID | None = None
    input_fingerprint: str = Field(pattern=_SHA256_PATTERN)
    configuration_version: int = Field(ge=1)
    environment_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    tenant_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    correlation_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)
    request_checksum: str = Field(pattern=_SHA256_PATTERN)
    published_at: datetime
    deadline_at: datetime

    @field_validator("published_at", "deadline_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
            raise ValueError("timestamp must be timezone-aware UTC")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def deadline_follows_publish(self) -> Self:
        if self.deadline_at <= self.published_at:
            raise ValueError("deadline_at must follow published_at")
        return self
