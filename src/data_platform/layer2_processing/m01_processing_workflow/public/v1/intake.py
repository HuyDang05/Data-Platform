"""Manifest intake outcome contract owned by L2-M01."""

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


class ManifestIntakeReceiptV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["MANIFEST_INTAKE_RECEIPT"] = "MANIFEST_INTAKE_RECEIPT"
    receipt_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    event_id: UUID
    semantic_intake_key: Sha256
    outcome: Literal["ACCEPTED", "DUPLICATE", "QUARANTINED"]
    processing_run_id: UUID | None
    reason_code: ReasonCode | None
    received_at: datetime
    correlation: CorrelationV1

    @field_validator("received_at")
    @classmethod
    def normalize_received_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("received_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def outcome_shape(self) -> "ManifestIntakeReceiptV1":
        if self.outcome == "QUARANTINED":
            if self.reason_code is None or self.processing_run_id is not None:
                raise ValueError("quarantine requires a reason and cannot expose a run")
        elif self.processing_run_id is None:
            raise ValueError("accepted and duplicate receipts require a run")
        return self


__all__ = ["ManifestIntakeReceiptV1"]
