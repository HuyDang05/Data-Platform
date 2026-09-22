"""v6 HITL review HTTP contracts. No queue task v4."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer1.contracts.v6.common import StrictLayer1V6Contract
from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    QuorumStatus,
    ReviewTaskStatus,
)
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewTask, ReviewType

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


class ReviewTaskSummary(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    task_id: UUID
    version: int = Field(ge=1)
    tenant_id: str = Field(pattern=_SCOPED_PATTERN)
    asset_id: UUID
    asset_version: int = Field(ge=1)
    proposal_id: UUID
    classification_run_id: UUID
    review_type: ReviewType
    reason_codes: tuple[str, ...] = ()
    required_domain: str | None = None
    required_role: str
    required_approval_count: int = Field(ge=1)
    priority: ReviewPriority
    status: ReviewTaskStatus
    assignment_status: AssignmentStatus
    claimed_by: str | None = None
    sla_due_at: datetime
    quorum_status: QuorumStatus | None = None
    created_at: datetime

    @field_validator("sla_due_at", "created_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


def review_task_summary(task: ReviewTask) -> ReviewTaskSummary:
    return ReviewTaskSummary(
        task_id=task.id,
        version=task.version,
        tenant_id=task.tenant_id,
        asset_id=task.asset_id,
        asset_version=task.asset_version,
        proposal_id=task.proposal_id,
        classification_run_id=task.classification_run_id,
        review_type=task.review_type,
        reason_codes=task.reason_codes,
        required_domain=task.required_domain,
        required_role=task.required_role.value,
        required_approval_count=task.required_approval_count,
        priority=task.priority,
        status=task.status,
        assignment_status=task.assignment_status,
        claimed_by=task.claimed_by,
        sla_due_at=task.sla_due_at,
        quorum_status=task.quorum_status,
        created_at=task.created_at,
    )


class ReassignRequest(StrictLayer1V6Contract):
    to_actor_id: str = Field(min_length=3, max_length=64)
    reason: str = Field(min_length=1, max_length=2000)


class FieldCorrectionInput(StrictLayer1V6Contract):
    claim_id: UUID
    field_path: str = Field(min_length=1, max_length=128)
    new_value: str = Field(min_length=1, max_length=4000)
    reason: str = Field(min_length=1, max_length=2000)
    controlled_ref: str | None = None


class SubmitDecisionRequest(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    action: Literal["APPROVE", "APPROVE_WITH_EDITS", "REJECT", "REQUEST_MORE_CONTEXT"]
    reason: str | None = Field(default=None, max_length=2000)
    missing_information: str | None = Field(default=None, max_length=2000)
    claim_ids: tuple[UUID, ...] = ()
    corrections: tuple[FieldCorrectionInput, ...] = ()
