"""M07 runtime, capability and event contracts."""

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    AppliedReviewReceiptV1,
    ReviewOutcomeV1,
    ReviewRequirementV1,
)

from .common import ErrorCode, ExactRefV1, ExecutionKind, Sha256, StrictContract


class M07CapabilityV1(StrictContract):
    contract: Literal["data-platform.l2.m07.capability.v1"] = "data-platform.l2.m07.capability.v1"
    available: bool
    execution_kind: ExecutionKind | None = None
    chunk_policy_ref: ExactRefV1 | None = None
    embedding_profile_ref: ExactRefV1 | None = None
    blocking_reasons: tuple[str, ...] = ()
    final_publication_available: Literal[False] = False

    @model_validator(mode="after")
    def readiness_is_honest(self) -> Self:
        if self.available and (
            self.execution_kind is None
            or self.chunk_policy_ref is None
            or self.embedding_profile_ref is None
            or self.blocking_reasons
        ):
            raise ValueError("available M07 capability requires exact profiles and no blockers")
        return self


class M07StepRequestV1(StrictContract):
    contract: Literal["data-platform.l2.m07.step-request.v1"] = (
        "data-platform.l2.m07.step-request.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    command_id: UUID
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    input_bundle_ref: ExactRefV1
    input_root: Sha256
    chunk_policy_ref: ExactRefV1
    embedding_profile_ref: ExactRefV1
    fencing_token: int = Field(ge=1)


class M07StepStatusV1(StrictContract):
    contract: Literal["data-platform.l2.m07.step-status.v1"] = "data-platform.l2.m07.step-status.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    state: Literal[
        "RUNNING",
        "WAITING_REVIEW",
        "WAITING_DEPENDENCY",
        "SEALED",
        "FAILED_RETRYABLE",
        "FAILED_TERMINAL",
        "CANCELLED",
    ]
    chunk_counts: dict[str, int] = Field(default_factory=dict)
    embedding_counts: dict[str, int] = Field(default_factory=dict)
    checkpoint_ref: ExactRefV1 | None = None
    result_refs: tuple[ExactRefV1, ...] = Field(default=(), max_length=64)
    reason_code: ErrorCode | None = None
    retryable: bool = False
    fencing_token: int = Field(ge=1)


class M07SealedEventV1(StrictContract):
    contract: Literal["data-platform.event-envelope.v1"] = "data-platform.event-envelope.v1"
    event_id: UUID
    event_type: Literal["layer2.chunk-set.sealed.v1", "layer2.embedding-set.sealed.v1"]
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    aggregate_id: str = Field(min_length=1, max_length=128)
    aggregate_version: int = Field(ge=1)
    occurred_at: datetime
    correlation_id: UUID
    causation_id: UUID | None = None
    payload_ref: ExactRefV1
    payload_checksum: Sha256

    @field_validator("occurred_at")
    @classmethod
    def aware_event_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        return value.astimezone(UTC)


__all__ = [
    "AppliedReviewReceiptV1",
    "M07CapabilityV1",
    "M07SealedEventV1",
    "M07StepRequestV1",
    "M07StepStatusV1",
    "ReviewOutcomeV1",
    "ReviewRequirementV1",
]
