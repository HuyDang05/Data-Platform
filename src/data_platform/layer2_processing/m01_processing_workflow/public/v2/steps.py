"""Generation-aware processing command and status contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import (
    CheckpointReferenceV1,
    CorrelationV1,
    EvidenceReferenceV1,
    ModuleId,
    ReasonCode,
    WorkflowContextV1,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1.steps import StepOperation

from .references import ExactRefV1, InputRole, ModuleInputBundleV1

_OPERATION_OWNER: dict[StepOperation, ModuleId] = {
    "INGEST_RECORDS": "L2-M02",
    "EXTRACT_DOCUMENT": "L2-M03",
    "NORMALIZE_DATA": "L2-M04",
    "RESOLVE_ENTITIES": "L2-M05",
    "EXTRACT_SEMANTICS": "L2-M06",
    "CHUNK_AND_EMBED": "L2-M07",
    "VALIDATE_QUALITY": "L2-M08",
}


class ProcessingStepCommandV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["PROCESSING_STEP_COMMAND"] = "PROCESSING_STEP_COMMAND"
    command_id: UUID
    target_module: ModuleId
    operation: StepOperation
    context: WorkflowContextV1
    attempt: int = Field(ge=1)
    max_attempts: int = Field(ge=1)
    lease_expires_at: datetime
    idempotency_key: Sha256
    semantic_effect_key: Sha256
    input_bundle: ModuleInputBundleV1
    checkpoint: CheckpointReferenceV1 | None = None

    @field_validator("lease_expires_at")
    @classmethod
    def normalize_lease(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("lease_expires_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_route_and_binding(self) -> Self:
        if _OPERATION_OWNER[self.operation] != self.target_module:
            raise ValueError("operation does not belong to target module")
        if self.input_bundle.organization_id != self.context.organization_id:
            raise ValueError("input bundle organization must match workflow context")
        if self.input_bundle.run_id != self.context.run_id:
            raise ValueError("input bundle run must match workflow context")
        if self.attempt > self.max_attempts:
            raise ValueError("attempt exceeds max_attempts")
        if self.target_module == "L2-M07":
            roles = {item.role for item in self.input_bundle.inputs}
            if not ({InputRole.NORMALIZATION_BATCH, InputRole.SEMANTIC_BATCH} & roles):
                raise ValueError("M07 requires normalized or semantic input")
            required = {
                InputRole.CHUNK_POLICY,
                InputRole.EMBEDDING_PROFILE,
                InputRole.ACCESS_POLICY,
            }
            if not required <= roles:
                raise ValueError("M07 requires exact chunk, embedding and access profiles")
        if self.target_module == "L2-M08":
            roles = {item.role for item in self.input_bundle.inputs}
            if InputRole.QUALITY_RULE_BUNDLE not in roles:
                raise ValueError("M08 requires an exact quality rule bundle")
            if InputRole.PRODUCER_SET not in roles:
                raise ValueError("M08 requires at least one exact producer set")
        return self


class ProcessingStepStatusV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["PROCESSING_STEP_STATUS"] = "PROCESSING_STEP_STATUS"
    status_id: UUID
    command_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    fencing_token: int = Field(ge=1)
    producer_module: ModuleId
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
    output_batch: ExactRefV1 | None = None
    evidence: tuple[EvidenceReferenceV1, ...] = Field(default=(), max_length=64)
    reason_code: ReasonCode | None = None
    retryable: bool = False
    progress_counts: dict[str, int] = Field(default_factory=dict)
    occurred_at: datetime
    correlation: CorrelationV1

    @field_validator("occurred_at")
    @classmethod
    def normalize_occurred_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_outcome(self) -> Self:
        if any(not key or value < 0 for key, value in self.progress_counts.items()):
            raise ValueError("progress counts require non-empty names and non-negative values")
        failed = self.state in {"FAILED_RETRYABLE", "FAILED_TERMINAL"}
        if failed and self.reason_code is None:
            raise ValueError("failure status requires a safe reason code")
        if self.retryable != (self.state == "FAILED_RETRYABLE"):
            raise ValueError("retryable must match FAILED_RETRYABLE")
        if self.state == "SEALED" and self.output_batch is None:
            raise ValueError("sealed status requires an exact output batch")
        if self.output_batch and self.output_batch.organization_id != self.organization_id:
            raise ValueError("output batch organization mismatch")
        return self


__all__ = ["ProcessingStepCommandV2", "ProcessingStepStatusV2"]
