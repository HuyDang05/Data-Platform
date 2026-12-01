"""Idempotent workflow control contract."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer2_processing.contracts.v1.common import StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import (
    CorrelationV1,
    ReasonCode,
)

ControlAction = Literal["PAUSE", "RESUME", "CANCEL", "REPLAY"]


class WorkflowControlCommandV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["WORKFLOW_CONTROL_COMMAND"] = "WORKFLOW_CONTROL_COMMAND"
    command_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    action: ControlAction
    expected_revision: int = Field(ge=1)
    actor_id: str = Field(min_length=1, max_length=128)
    reason_code: ReasonCode
    requested_at: datetime
    correlation: CorrelationV1

    @field_validator("requested_at")
    @classmethod
    def normalize_requested_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("requested_at must be timezone-aware")
        return value.astimezone(UTC)


__all__ = ["ControlAction", "WorkflowControlCommandV1"]
