"""Human review task, lease, decision, effect and wait-set contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import ExactRefV1, ReasonCode


class ReviewTaskV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    task_id: UUID
    requirement_ref: ExactRefV1
    task_version: int = Field(ge=1)
    state: Literal[
        "OPEN",
        "CLAIMED",
        "APPROVED",
        "EDITED",
        "REJECTED",
        "REWORK_REQUESTED",
        "EXPIRED",
        "CANCELLED",
        "STALE",
    ]
    target_ref: ExactRefV1
    assigned_role: str = Field(min_length=1, max_length=64)
    claimant_id: str | None = Field(default=None, min_length=1, max_length=256)
    lease_id: UUID | None = None
    lease_expires_at: datetime | None = None
    due_at: datetime
    evidence_package_ref: ExactRefV1
    allowed_actions: tuple[Literal["APPROVE", "EDIT", "REJECT", "REWORK"], ...]


class ReviewDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    decision_id: UUID
    task_id: UUID
    expected_task_version: int = Field(ge=1)
    expected_target_ref: ExactRefV1
    expected_generation: int = Field(ge=0)
    lease_id: UUID
    action: Literal["APPROVE", "EDIT", "REJECT", "REWORK"]
    reason_code: ReasonCode
    note: str | None = Field(default=None, max_length=2000)
    patch: tuple[dict[str, object], ...] | None = Field(default=None, max_length=20)
    evidence_refs: tuple[ExactRefV1, ...] = ()
    requested_at: datetime
    request_hash: Sha256

    @model_validator(mode="after")
    def valid_patch(self) -> Self:
        if self.action == "EDIT" and not self.patch:
            raise ValueError("EDIT requires patch")
        if self.action != "EDIT" and self.patch is not None:
            raise ValueError("only EDIT may carry patch")
        return self


class ReviewEffectV1(StrictContract):
    outcome_id: str = Field(min_length=1, max_length=128)
    decision_ref: ExactRefV1
    state: Literal["PENDING", "APPLIED", "FAILED"]
    receipt_ref: ExactRefV1 | None = None
    failure_code: ReasonCode | None = None


class WaitSetV1(StrictContract):
    wait_set_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    run_id: UUID
    generation: int = Field(ge=0)
    human_blockers: tuple[ExactRefV1, ...] = ()
    owner_effect_blockers: tuple[ExactRefV1, ...] = ()
    quality_blockers: tuple[ExactRefV1, ...] = ()
    status: Literal["OPEN", "RESOLVED", "CANCELLED"]


__all__ = ["ReviewDecisionV1", "ReviewEffectV1", "ReviewTaskV1", "WaitSetV1"]
