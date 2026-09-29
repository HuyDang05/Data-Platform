"""Layer 2 v1 run status and intake task envelopes."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer2.contracts.v1.common import StrictLayer2V1Contract
from data_platform.layer2.domain.run_states import (
    DatasetDisposition,
    ProcessingPhase,
    ProcessingRunStatus,
)

FORBIDDEN_RUN_STATUS_FIELDS = frozenset(
    {
        "payload",
        "event",
        "secret_ref",
        "raw_reference",
        "raw_event",
        "credential",
        "password",
        "api_key",
        "token",
        "bearer",
        "refresh_token",
        "private_key",
        "source_id",
        "source_type",
    }
)


class ProcessingRunStatusView(StrictLayer2V1Contract):
    """Public run status. Omits raw event payload, secret_ref, and raw_reference."""

    schema_version: Literal["1.0"] = "1.0"
    run_id: UUID
    tenant_id: str
    status: ProcessingRunStatus
    processing_plan_id: UUID
    processing_plan_version: int = Field(ge=1)
    asset_id: UUID
    asset_version: int = Field(ge=1)
    asset_type: str | None = None
    route: str | None = None
    origin_event_id: UUID | None = None
    plan_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    error_code: str | None = None
    correlation_id: UUID
    created_at: datetime
    updated_at: datetime
    current_phase: ProcessingPhase | None = None
    current_step_key: str | None = None
    step_status: str | None = None
    attempt_count: int | None = Field(default=None, ge=0)
    committed_batch_count: int | None = Field(default=None, ge=0)
    extracted_record_count: int | None = Field(default=None, ge=0)
    accepted_count: int | None = Field(default=None, ge=0)
    quarantined_count: int | None = Field(default=None, ge=0)
    warning_count: int | None = Field(default=None, ge=0)
    dataset_disposition: DatasetDisposition | None = None
    normalized_artifact_ref: str | None = None
    quality_report_ref: str | None = None
    last_checkpoint_at: datetime | None = None
    last_redacted_error: str | None = None

    @classmethod
    def from_stored_run(cls, row: Mapping[str, object]) -> Self:
        payload = {
            key: row[key] for key in cls.model_fields if key in row and key != "schema_version"
        }
        if "status" in payload:
            payload["status"] = ProcessingRunStatus(str(payload["status"]))
        if payload.get("current_phase") is not None:
            payload["current_phase"] = ProcessingPhase(str(payload["current_phase"]))
        if payload.get("dataset_disposition") is not None:
            payload["dataset_disposition"] = DatasetDisposition(str(payload["dataset_disposition"]))
        return cls.model_validate(payload)

    @field_validator("created_at", "updated_at", "last_checkpoint_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


class Layer2IntakeTaskV1(StrictLayer2V1Contract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    operation: Literal["intake_published_asset"] = "intake_published_asset"
    tenant_id: str
    correlation_id: UUID
    published_at: datetime
    event: dict[str, Any]

    @field_validator("published_at")
    @classmethod
    def published_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at must be timezone-aware")
        return value.astimezone(UTC)
