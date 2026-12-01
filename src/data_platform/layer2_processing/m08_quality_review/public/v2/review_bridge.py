"""Breaking-safe exact owner review bridge V2."""

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m08_quality_review.public.v1.common import (
    ActorAttestationV1,
    ExactRefV1,
)

OwnerModule = Literal["L2-M05", "L2-M06", "L2-M07"]


class ReviewRequirementV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    requirement_id: str = Field(min_length=1, max_length=128)
    producer_module: OwnerModule
    root_run_id: str = Field(min_length=1, max_length=128)
    generation: int = Field(ge=0)
    target_ref: ExactRefV1
    dependency_scope_ref: ExactRefV1
    issue_codes: tuple[str, ...] = Field(min_length=1)
    issue_set_hash: Sha256
    evidence_package_ref: ExactRefV1
    allowed_actions: tuple[Literal["APPROVE", "EDIT", "REJECT", "REWORK"], ...] = Field(
        min_length=1
    )
    required_role: str = Field(min_length=1, max_length=64)
    due_policy_ref: ExactRefV1
    blocking: bool
    input_binding_hash: Sha256


class ReviewOutcomeV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    outcome_id: str = Field(min_length=1, max_length=128)
    decision_ref: ExactRefV1
    owner_module: OwnerModule
    target_ref: ExactRefV1
    input_binding_hash: Sha256
    expected_owner_revision: int = Field(ge=1)
    generation: int = Field(ge=0)
    cancellation_fence: int = Field(ge=1)
    action: Literal["APPROVE", "EDIT", "REJECT", "REWORK"]
    patch_ref: ExactRefV1 | None = None
    approved_evidence_refs: tuple[ExactRefV1, ...] = ()
    actor_attestation: ActorAttestationV1
    outcome_checksum: Sha256

    @model_validator(mode="after")
    def edit_has_patch(self) -> Self:
        if self.action == "EDIT" and self.patch_ref is None:
            raise ValueError("EDIT requires patch ref")
        return self


class AppliedReviewReceiptV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    receipt_id: str = Field(min_length=1, max_length=128)
    owner_module: OwnerModule
    outcome_id: str = Field(min_length=1, max_length=128)
    old_target_ref: ExactRefV1
    new_target_ref: ExactRefV1 | None = None
    rejection_ref: ExactRefV1 | None = None
    application_state: Literal[
        "APPLIED", "REJECTED_STALE", "REJECTED_INVALID", "REWORK_REQUESTED", "DUPLICATE_REUSED"
    ]
    applied_revision: int = Field(ge=1)
    input_binding_hash: Sha256
    result_checksum: Sha256
    applied_at: datetime


__all__ = ["AppliedReviewReceiptV2", "ReviewOutcomeV2", "ReviewRequirementV2"]
