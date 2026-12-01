"""M06 command, status, invocation and review application contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ModuleInputBundleV1
from data_platform.layer2_processing.m08_quality_review.public.v1 import (
    AppliedReviewReceiptV1,
    ReviewOutcomeV1,
)

from .batches import SemanticBatchReferenceV1
from .common import SemanticExecutionMode, Sha256, StrictContract


class SemanticStepCommandV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CONSUME_SEMANTIC_STEP"] = "CONSUME_SEMANTIC_STEP"
    command_id: UUID
    input_bundle: ModuleInputBundleV1
    mode: SemanticExecutionMode
    fencing_token: int = Field(ge=1)
    idempotency_key: Sha256
    effect_key: Sha256
    deadline_at: datetime

    @field_validator("deadline_at")
    @classmethod
    def normalize_deadline(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("deadline_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def model_profile_is_explicit(self) -> Self:
        roles = {item.role.value for item in self.input_bundle.inputs}
        if self.mode != SemanticExecutionMode.RULE_ONLY and "MODEL_PROFILE" not in roles:
            raise ValueError("model execution requires a pinned MODEL_PROFILE input")
        return self


class SemanticStepStatusV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["SEMANTIC_STEP_STATUS"] = "SEMANTIC_STEP_STATUS"
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    fencing_token: int = Field(ge=1)
    state: Literal[
        "ACCEPTED",
        "RUNNING",
        "WAITING_REVIEW",
        "REWORK_REQUIRED",
        "SEALED",
        "FAILED_RETRYABLE",
        "FAILED_TERMINAL",
        "CANCELLED",
    ]
    input_root: Sha256
    output_batch: SemanticBatchReferenceV1 | None = None
    reason_code: str | None = Field(default=None, min_length=1, max_length=64)
    updated_at: datetime

    @field_validator("updated_at")
    @classmethod
    def normalize_updated_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("updated_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_terminal_status(self) -> Self:
        if self.state == "SEALED" and self.output_batch is None:
            raise ValueError("sealed status requires an output batch")
        if self.state.startswith("FAILED") and self.reason_code is None:
            raise ValueError("failed status requires a safe reason code")
        return self


class InvocationSummaryV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    invocation_id: str = Field(min_length=1, max_length=128)
    request_key: Sha256
    generation: int = Field(ge=0)
    agent_role: Literal["GENERATOR", "CRITIC"]
    profile_digest: Sha256
    model_digest: Sha256
    tokenizer_digest: Sha256
    state: Literal["RESERVED", "RUNNING", "RESPONDED", "FAILED", "UNCERTAIN"]
    attempt_count: int = Field(ge=0, le=3)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    evidence_lookups: int = Field(ge=0, le=6)
    cost_microunits: int = Field(ge=0)
    reason_code: str | None = Field(default=None, max_length=64)


class ApplySemanticReviewRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["APPLY_SEMANTIC_REVIEW"] = "APPLY_SEMANTIC_REVIEW"
    organization_id: str = Field(min_length=1, max_length=64)
    outcome: ReviewOutcomeV1
    expected_artifact_root: Sha256

    @model_validator(mode="after")
    def owner_and_tenant_match(self) -> Self:
        if self.outcome.organization_id != self.organization_id:
            raise ValueError("review outcome organization mismatch")
        if self.outcome.target.owner != "L2-M06":
            raise ValueError("M06 may apply only M06-owned review outcomes")
        return self


class SemanticErrorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    error_code: str = Field(min_length=1, max_length=64)
    retryable: bool
    incident_id: UUID
    field_path: str | None = Field(default=None, max_length=512)


__all__ = [
    "AppliedReviewReceiptV1",
    "ApplySemanticReviewRequestV1",
    "InvocationSummaryV1",
    "SemanticErrorV1",
    "SemanticStepCommandV1",
    "SemanticStepStatusV1",
]
