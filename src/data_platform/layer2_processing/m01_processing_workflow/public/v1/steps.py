"""Reference-only command and status contracts for L2 processing steps."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1_integration.contracts.v1 import ConnectorReadReferenceV1, PublishedAssetV1
from data_platform.layer2_processing.contracts.v1.common import StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import (
    CheckpointReferenceV1,
    CorrelationV1,
    EvidenceReferenceV1,
    ImmutableArtifactReferenceV1,
    ModuleId,
    ReasonCode,
    Sha256,
    WorkflowContextV1,
)

StepOperation = Literal[
    "INGEST_RECORDS",
    "EXTRACT_DOCUMENT",
    "NORMALIZE_DATA",
    "RESOLVE_ENTITIES",
    "EXTRACT_SEMANTICS",
    "CHUNK_AND_EMBED",
    "VALIDATE_QUALITY",
]
_OPERATION_OWNER = {
    "INGEST_RECORDS": "L2-M02",
    "EXTRACT_DOCUMENT": "L2-M03",
    "NORMALIZE_DATA": "L2-M04",
    "RESOLVE_ENTITIES": "L2-M05",
    "EXTRACT_SEMANTICS": "L2-M06",
    "CHUNK_AND_EMBED": "L2-M07",
    "VALIDATE_QUALITY": "L2-M08",
}


class SourceHandoffV1(StrictContract):
    read_reference: ConnectorReadReferenceV1
    published_asset: PublishedAssetV1


class ProcessingStepCommandV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["PROCESSING_STEP_COMMAND"] = "PROCESSING_STEP_COMMAND"
    command_id: UUID
    target_module: ModuleId
    operation: StepOperation
    context: WorkflowContextV1
    attempt: int = Field(ge=1)
    max_attempts: int = Field(ge=1)
    fencing_token: int = Field(ge=1)
    lease_expires_at: datetime
    idempotency_key: Sha256
    semantic_effect_key: Sha256
    source_handoff: SourceHandoffV1 | None
    input_artifacts: tuple[ImmutableArtifactReferenceV1, ...] = Field(max_length=64)
    checkpoint: CheckpointReferenceV1 | None

    @field_validator("lease_expires_at")
    @classmethod
    def normalize_lease(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("lease_expires_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_route_and_payload_boundary(self) -> ProcessingStepCommandV1:
        if _OPERATION_OWNER[self.operation] != self.target_module:
            raise ValueError("operation does not belong to target module")
        is_reader = self.target_module in {"L2-M02", "L2-M03"}
        if is_reader != (self.source_handoff is not None):
            raise ValueError("source handoff is required only for M02/M03")
        if not is_reader and not self.input_artifacts:
            raise ValueError("downstream steps require immutable input artifacts")
        return self


class ProcessingStepStatusV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["PROCESSING_STEP_STATUS"] = "PROCESSING_STEP_STATUS"
    status_id: UUID
    command_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    producer_module: ModuleId
    state: Literal[
        "RUNNING",
        "CHECKPOINTED",
        "SUCCEEDED",
        "RETRYABLE_FAILED",
        "NON_RETRYABLE_FAILED",
        "CANCELLED",
        "QUARANTINED",
        "REFERENCE_REVOKED",
    ]
    attempt: int = Field(ge=1)
    fencing_token: int = Field(ge=1)
    retryable: bool
    reason_code: ReasonCode | None
    checkpoint: CheckpointReferenceV1 | None
    output_artifacts: tuple[ImmutableArtifactReferenceV1, ...] = Field(max_length=64)
    evidence: tuple[EvidenceReferenceV1, ...] = Field(max_length=64)
    effect_receipt_id: Sha256 | None
    occurred_at: datetime
    correlation: CorrelationV1

    @field_validator("occurred_at")
    @classmethod
    def normalize_occurred_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_outcome(self) -> ProcessingStepStatusV1:
        failed = self.state in {
            "RETRYABLE_FAILED",
            "NON_RETRYABLE_FAILED",
            "QUARANTINED",
            "REFERENCE_REVOKED",
        }
        if failed and self.reason_code is None:
            raise ValueError("failure status requires a safe reason code")
        if self.state == "SUCCEEDED" and self.effect_receipt_id is None:
            raise ValueError("success requires an effect receipt")
        if self.retryable != (self.state == "RETRYABLE_FAILED"):
            raise ValueError("retryable must match RETRYABLE_FAILED")
        return self


__all__ = ["ProcessingStepCommandV1", "ProcessingStepStatusV1", "SourceHandoffV1", "StepOperation"]
