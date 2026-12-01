"""Gold fixture and deterministic evaluation contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import BasisPoints, SafeCode


class FixtureRole(StrEnum):
    CALIBRATION = "CALIBRATION"
    HELD_OUT = "HELD_OUT"


class PromotionDecision(StrEnum):
    PROMOTE_AUTO_LINK = "PROMOTE_AUTO_LINK"
    REVIEW_ONLY = "REVIEW_ONLY"
    REJECT_POLICY = "REJECT_POLICY"


class GoldFixtureVersionV1(StrictContract):
    fixture_id: str = Field(min_length=1, max_length=128)
    fixture_version: str = Field(min_length=1, max_length=64)
    fixture_checksum: Sha256
    role: FixtureRole
    entity_cluster_ids: tuple[str, ...] = Field(min_length=1)
    positive_pair_count: int = Field(ge=0)
    negative_pair_count: int = Field(ge=0)


class EntityResolutionEvaluationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RESOLUTION_EVALUATION"] = "ENTITY_RESOLUTION_EVALUATION"
    evaluation_id: Sha256
    policy_checksum: Sha256
    calibration_fixture_checksum: Sha256
    held_out_fixture_checksum: Sha256
    segment_id: str = Field(min_length=1, max_length=128)
    candidate_positive_total: int = Field(ge=0)
    candidate_positive_found: int = Field(ge=0)
    tp: int = Field(ge=0)
    fp: int = Field(ge=0)
    tn: int = Field(ge=0)
    fn: int = Field(ge=0)
    precision_numerator: int = Field(ge=0)
    precision_denominator: int = Field(ge=0)
    recall_numerator: int = Field(ge=0)
    recall_denominator: int = Field(ge=0)
    precision_bp: BasisPoints = 0
    precision_lower_bound_bp: BasisPoints = 0
    recall_bp: BasisPoints = 0
    f1_bp: BasisPoints = 0
    candidate_recall_bp: BasisPoints = 0
    auto_or_review_recall_bp: BasisPoints = 0
    coverage_bp: BasisPoints = 0
    pairwise_false_merge_bp: BasisPoints
    pairwise_false_split_bp: BasisPoints
    cluster_false_merge_bp: BasisPoints
    cluster_false_split_bp: BasisPoints
    sample_sufficient: bool
    promotion_decision: PromotionDecision
    reason_codes: tuple[SafeCode, ...] = ()
    evaluation_checksum: Sha256

    @model_validator(mode="after")
    def counts_are_consistent(self) -> "EntityResolutionEvaluationV1":
        if self.candidate_positive_found > self.candidate_positive_total:
            raise ValueError("candidate positives found exceeds population")
        if self.precision_numerator != self.tp or self.precision_denominator != self.tp + self.fp:
            raise ValueError("precision counts are inconsistent")
        if self.recall_numerator != self.tp or self.recall_denominator != self.tp + self.fn:
            raise ValueError("recall counts are inconsistent")
        if (
            self.promotion_decision == PromotionDecision.PROMOTE_AUTO_LINK
            and not self.sample_sufficient
        ):
            raise ValueError("insufficient sample cannot promote auto-link")
        return self


__all__ = [
    "EntityResolutionEvaluationV1",
    "FixtureRole",
    "GoldFixtureVersionV1",
    "PromotionDecision",
]
