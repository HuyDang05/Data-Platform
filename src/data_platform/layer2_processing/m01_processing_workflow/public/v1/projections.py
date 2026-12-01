"""Safe, read-only M01 operation projections."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import (
    CorrelationV1,
    ReasonCode,
    Sha256,
)

RunStateV1 = Literal[
    "PLANNED",
    "RUNNING",
    "PAUSE_REQUESTED",
    "PAUSED",
    "CANCEL_REQUESTED",
    "SUCCEEDED",
    "FAILED",
    "CANCELLED",
    "QUARANTINED",
]


class StepCountsV1(StrictContract):
    total: int = Field(ge=0)
    pending: int = Field(ge=0)
    active: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    skipped: int = Field(ge=0)
    cancelled: int = Field(ge=0)
    quarantined: int = Field(ge=0)

    @model_validator(mode="after")
    def counts_fit_total(self) -> "StepCountsV1":
        subtotal = (
            self.pending
            + self.active
            + self.succeeded
            + self.failed
            + self.skipped
            + self.cancelled
            + self.quarantined
        )
        if subtotal != self.total:
            raise ValueError("step counts must sum to total")
        return self


class ProcessingRunStatusV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    run_id: UUID
    run_kind: Literal["ORIGINAL", "REPLAY"]
    root_run_id: UUID
    replay_of_run_id: UUID | None
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    state: RunStateV1
    revision: int = Field(ge=1)
    snapshot_id: UUID
    snapshot_checksum: Sha256
    step_counts: StepCountsV1
    terminal_reason_code: ReasonCode | None
    created_at: datetime
    updated_at: datetime
    correlation: CorrelationV1

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamps must be timezone-aware")
        return value.astimezone(UTC)


__all__ = ["ProcessingRunStatusV1", "RunStateV1", "StepCountsV1"]
