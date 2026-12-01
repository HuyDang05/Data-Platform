"""Owner-neutral review intake, outcome and applied-receipt contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class ReviewTargetV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    owner: Literal["L2-M05", "L2-M06", "L2-M07"]
    kind: str = Field(min_length=1, max_length=64)
    object_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    checksum: Sha256


class ReviewRunBindingV1(StrictContract):
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    input_root: Sha256
    fencing_token: int = Field(ge=1)


class ReviewRequirementV1(StrictContract):
    contract: Literal["data-platform.l2.review-requirement.v1"] = (
        "data-platform.l2.review-requirement.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    requirement_id: str = Field(min_length=1, max_length=128)
    target: ReviewTargetV1
    binding: ReviewRunBindingV1
    reason_codes: tuple[str, ...] = Field(min_length=1)
    evidence_root: Sha256
    policy_root: Sha256
    idempotency_key: Sha256

    @model_validator(mode="after")
    def tenant_matches(self) -> Self:
        if self.target.organization_id != self.organization_id:
            raise ValueError("review target organization mismatch")
        if len(set(self.reason_codes)) != len(self.reason_codes):
            raise ValueError("review reason codes must be unique")
        return self


class ReviewOutcomeV1(StrictContract):
    contract: Literal["data-platform.l2.review-outcome.v1"] = "data-platform.l2.review-outcome.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    outcome_id: str = Field(min_length=1, max_length=128)
    requirement_id: str = Field(min_length=1, max_length=128)
    target: ReviewTargetV1
    binding: ReviewRunBindingV1
    action: Literal["ACCEPT", "REJECT", "EDIT", "REWORK"]
    edited_payload_ref: str | None = Field(default=None, min_length=1, max_length=1024)
    edited_payload_checksum: Sha256 | None = None
    reviewer_ref: str = Field(min_length=1, max_length=256)
    decided_at: datetime
    outcome_checksum: Sha256

    @field_validator("decided_at")
    @classmethod
    def normalize_decision_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("decided_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_edit_and_tenant(self) -> Self:
        if self.target.organization_id != self.organization_id:
            raise ValueError("review target organization mismatch")
        has_edit = self.edited_payload_ref is not None and self.edited_payload_checksum is not None
        if self.action == "EDIT" and not has_edit:
            raise ValueError("EDIT requires a protected payload reference and checksum")
        if self.action != "EDIT" and (
            self.edited_payload_ref is not None or self.edited_payload_checksum is not None
        ):
            raise ValueError("only EDIT may carry an edited payload reference")
        return self


class AppliedReviewReceiptV1(StrictContract):
    contract: Literal["data-platform.l2.applied-review-receipt.v1"] = (
        "data-platform.l2.applied-review-receipt.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    receipt_id: str = Field(min_length=1, max_length=128)
    outcome_id: str = Field(min_length=1, max_length=128)
    target: ReviewTargetV1
    binding: ReviewRunBindingV1
    application_state: Literal[
        "APPLIED",
        "REJECTED_STALE",
        "REJECTED_INVALID",
        "REWORK_REQUESTED",
        "DUPLICATE_REUSED",
    ]
    result_object_id: str | None = Field(default=None, min_length=1, max_length=128)
    result_checksum: Sha256 | None = None
    applied_at: datetime
    receipt_checksum: Sha256

    @field_validator("applied_at")
    @classmethod
    def normalize_applied_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("applied_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def valid_result_and_tenant(self) -> Self:
        if self.target.organization_id != self.organization_id:
            raise ValueError("review target organization mismatch")
        if (self.result_object_id is None) != (self.result_checksum is None):
            raise ValueError("result object and checksum must be provided together")
        return self


__all__ = [
    "AppliedReviewReceiptV1",
    "ReviewOutcomeV1",
    "ReviewRequirementV1",
    "ReviewRunBindingV1",
    "ReviewTargetV1",
]
