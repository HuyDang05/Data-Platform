"""Strict technical values used by the L2-M01 public protocol."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer2_processing.contracts.v1 import (
    EvidenceReferenceV1,
    ImmutableArtifactReferenceV1,
)
from data_platform.layer2_processing.contracts.v1.common import StrictContract

Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
ReasonCode = Annotated[str, Field(pattern=r"^L2-[A-Z0-9]+(?:-[A-Z0-9]+)*$")]
ModuleId = Literal["L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08"]


class CorrelationV1(StrictContract):
    correlation_id: UUID
    causation_id: UUID | None = None


class CheckpointReferenceV1(StrictContract):
    checkpoint_reference_id: UUID
    owner_module: ModuleId
    checkpoint_version: str = Field(pattern=r"^[1-9][0-9]*\.[0-9]+$")
    checkpoint_id: str = Field(min_length=1, max_length=256)
    checksum_sha256: Sha256


class WorkflowContextV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_run_id: UUID
    snapshot_id: UUID
    snapshot_checksum: Sha256
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    deadline_at: datetime
    correlation: CorrelationV1

    @field_validator("deadline_at")
    @classmethod
    def normalize_deadline(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("deadline_at must be timezone-aware")
        return value.astimezone(UTC)


__all__ = [
    "CheckpointReferenceV1",
    "CorrelationV1",
    "EvidenceReferenceV1",
    "ImmutableArtifactReferenceV1",
    "ModuleId",
    "ReasonCode",
    "Sha256",
    "WorkflowContextV1",
]
