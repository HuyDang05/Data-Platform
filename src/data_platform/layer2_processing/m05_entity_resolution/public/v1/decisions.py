"""Conflict, decision and review requirement contracts."""

from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import BasisPoints, ConflictSeverity, DecisionZone, SafeCode


class ConflictAssessmentV1(StrictContract):
    conflict_code: SafeCode
    severity: ConflictSeverity
    rule_version: str = Field(min_length=1, max_length=64)
    evidence_root: Sha256


class EntityLinkDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_LINK_DECISION"] = "ENTITY_LINK_DECISION"
    organization_id: str = Field(min_length=1, max_length=64)
    decision_id: Sha256
    candidate_id: Sha256
    candidate_version: int = Field(ge=1)
    feature_vector_checksum: Sha256
    conflicts: tuple[ConflictAssessmentV1, ...] = Field(max_length=64)
    pre_conflict_score_bp: BasisPoints
    auto_link_threshold_bp: BasisPoints
    review_threshold_bp: BasisPoints
    minimum_evidence_satisfied: bool
    decision_zone: DecisionZone
    policy_checksum: Sha256
    review_outcome_checksum: Sha256 | None = None
    reason_codes: tuple[SafeCode, ...] = ()
    evidence_root: Sha256
    predecessor_decision_id: Sha256 | None = None
    decision_checksum: Sha256

    @model_validator(mode="after")
    def conflict_gate_is_enforced(self) -> "EntityLinkDecisionV1":
        severities = {item.severity for item in self.conflicts}
        if ConflictSeverity.FATAL in severities and self.decision_zone != DecisionZone.NO_LINK:
            raise ValueError("fatal conflict requires NO_LINK")
        if (
            ConflictSeverity.REVIEWABLE in severities
            and self.decision_zone == DecisionZone.AUTO_LINK
        ):
            raise ValueError("reviewable conflict caps decision at review")
        if not self.minimum_evidence_satisfied and self.decision_zone == DecisionZone.AUTO_LINK:
            raise ValueError("auto-link requires minimum evidence")
        return self


class EntityReviewRequirementV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_REVIEW_REQUIREMENT"] = "ENTITY_REVIEW_REQUIREMENT"
    organization_id: str = Field(min_length=1, max_length=64)
    review_requirement_id: Sha256
    candidate_id: Sha256
    candidate_version: int = Field(ge=1)
    candidate_checksum: Sha256
    ordered_member_version_ids: tuple[Sha256, ...] = Field(min_length=2)
    feature_vector_checksum: Sha256
    conflict_root: Sha256
    threshold_policy_checksum: Sha256
    reason_codes: tuple[SafeCode, ...] = Field(min_length=1)
    requirement_checksum: Sha256


__all__ = ["ConflictAssessmentV1", "EntityLinkDecisionV1", "EntityReviewRequirementV1"]
