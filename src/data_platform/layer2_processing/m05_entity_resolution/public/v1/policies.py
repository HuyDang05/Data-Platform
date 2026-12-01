"""Immutable resolution policy contracts."""

from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import (
    BasisPoints,
    CandidateKind,
    CanonicalizationVersion,
    EntityType,
    RelationType,
    SafeCode,
)


class ResolutionLimitsV1(StrictContract):
    max_candidates_per_member: int = Field(default=200, ge=1, le=200)
    max_similarity_block_candidates: int = Field(default=100, ge=1, le=100)
    max_pairs_per_unit: int = Field(default=20_000, ge=1, le=20_000)
    max_affected_heads: int = Field(default=100, ge=1, le=100)
    max_affected_members: int = Field(default=1_000, ge=1, le=1_000)
    max_impact_edges: int = Field(default=10_000, ge=1, le=10_000)
    max_canonical_bytes_per_unit: int = Field(default=8 * 1024 * 1024, ge=1)
    max_seconds_per_unit: int = Field(default=30, ge=1)


class SegmentPromotionGateV1(StrictContract):
    segment_id: str = Field(min_length=1, max_length=128)
    entity_type: EntityType
    minimum_positive_pairs: int = Field(default=200, ge=1)
    minimum_negative_pairs: int = Field(default=1_000, ge=1)
    minimum_precision_bp: BasisPoints = 9_950
    minimum_precision_lower_bound_bp: BasisPoints = 9_900
    minimum_candidate_recall_bp: BasisPoints = 9_500
    minimum_auto_or_review_recall_bp: BasisPoints = 9_900
    maximum_false_merge_bp: BasisPoints = 50
    maximum_false_split_bp: BasisPoints = 500


class DeterministicLinkRuleV1(StrictContract):
    """An explicitly approved exact-match rule (the deterministic matching tier).

    Probabilistic auto-link still requires a gold-set segment promotion.  A
    deterministic rule instead links only on exact agreement of evidence the
    policy declares authoritative:

    * ``SAME_ENTITY``: both members carry the same value for a *trusted*
      schema binding (e.g. a system customer code), no trusted binding
      disagrees, there is no FATAL conflict and every REVIEWABLE conflict is
      listed in ``tolerated_conflicts``.
    * ``TYPED_RELATION``: an exact typed reference (e.g. ``order.customer_code``
      -> ``customer.customer_code``) of a relation rule that does not itself
      require review.
    """

    rule_id: SafeCode
    candidate_kind: CandidateKind
    entity_types: tuple[EntityType, ...] = ()
    relation_types: tuple[RelationType, ...] = ()
    tolerated_conflicts: tuple[SafeCode, ...] = ()

    @model_validator(mode="after")
    def scope_matches_kind(self) -> "DeterministicLinkRuleV1":
        if self.candidate_kind == CandidateKind.SAME_ENTITY:
            if not self.entity_types or self.relation_types:
                raise ValueError("same-entity rules are scoped by entity types only")
        elif not self.relation_types or self.entity_types:
            raise ValueError("typed-relation rules are scoped by relation types only")
        return self


class EntityResolutionPolicyV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RESOLUTION_POLICY"] = "ENTITY_RESOLUTION_POLICY"
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_checksum: Sha256
    canonicalization_version: CanonicalizationVersion = "L2-M05-CANONICAL-JSON-V1"
    blocking_version: str = Field(min_length=1, max_length=64)
    feature_version: str = Field(min_length=1, max_length=64)
    conflict_version: str = Field(min_length=1, max_length=64)
    threshold_version: str = Field(min_length=1, max_length=64)
    survivorship_version: str = Field(min_length=1, max_length=64)
    auto_link_threshold_bp: BasisPoints = 9_000
    review_threshold_bp: BasisPoints = 7_000
    auto_link_enabled: bool = False
    limits: ResolutionLimitsV1 = ResolutionLimitsV1()
    promotion_gates: tuple[SegmentPromotionGateV1, ...] = ()
    predecessor_checksum: Sha256 | None = None
    # Omitted from serialization when empty so policies registered before
    # deterministic rules existed keep their stored payload byte-for-byte.
    deterministic_rules: tuple[DeterministicLinkRuleV1, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def thresholds_are_ordered(self) -> "EntityResolutionPolicyV1":
        if self.review_threshold_bp > self.auto_link_threshold_bp:
            raise ValueError("review threshold cannot exceed auto-link threshold")
        if self.auto_link_enabled and not self.promotion_gates:
            raise ValueError("auto-link requires an approved segment promotion gate")
        return self


__all__ = [
    "DeterministicLinkRuleV1",
    "EntityResolutionPolicyV1",
    "ResolutionLimitsV1",
    "SegmentPromotionGateV1",
]
