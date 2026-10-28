"""L2-M05 DRAFT v1 public contracts."""

from .candidates import (
    BlockAdmissionV1,
    CandidateFeatureV1,
    CandidateFeatureVectorV1,
    EntityCandidateV1,
    FeatureAvailability,
)
from .checkpoints import EntityResolutionCheckpointV1, ResolutionCheckpointKind
from .common import (
    BasisPoints,
    CandidateKind,
    ConflictSeverity,
    DecisionZone,
    EntityResolutionInputBindingV1,
    EntityType,
    RelationType,
    SafeCode,
)
from .decisions import ConflictAssessmentV1, EntityLinkDecisionV1, EntityReviewRequirementV1
from .entities import (
    CanonicalAttributeV1,
    CanonicalEntitySnapshotV1,
    EntityMembershipV1,
    EntityRelationV1,
    EntityTransitionV1,
    MembershipState,
    TransitionKind,
    TransitionState,
)
from .evaluation import (
    EntityResolutionEvaluationV1,
    FixtureRole,
    GoldFixtureVersionV1,
    PromotionDecision,
)
from .members import EntityMemberVersionV1
from .policies import EntityResolutionPolicyV1, ResolutionLimitsV1, SegmentPromotionGateV1
from .reader import (
    EntityResolutionBatchPageV1,
    EntityResolutionBatchReaderV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionBatchReferenceV1,
)
from .registry import SUPPORTED_CONTRACTS, supports

__all__ = [
    "SUPPORTED_CONTRACTS",
    "BasisPoints",
    "BlockAdmissionV1",
    "CandidateFeatureV1",
    "CandidateFeatureVectorV1",
    "CandidateKind",
    "CanonicalAttributeV1",
    "CanonicalEntitySnapshotV1",
    "ConflictAssessmentV1",
    "ConflictSeverity",
    "DecisionZone",
    "EntityCandidateV1",
    "EntityLinkDecisionV1",
    "EntityMemberVersionV1",
    "EntityMembershipV1",
    "EntityRelationV1",
    "EntityResolutionBatchPageV1",
    "EntityResolutionBatchReadRequestV1",
    "EntityResolutionBatchReaderV1",
    "EntityResolutionBatchReferenceV1",
    "EntityResolutionCheckpointV1",
    "EntityResolutionEvaluationV1",
    "EntityResolutionInputBindingV1",
    "EntityResolutionPolicyV1",
    "EntityReviewRequirementV1",
    "EntityTransitionV1",
    "EntityType",
    "FeatureAvailability",
    "FixtureRole",
    "GoldFixtureVersionV1",
    "MembershipState",
    "PromotionDecision",
    "RelationType",
    "ResolutionCheckpointKind",
    "ResolutionLimitsV1",
    "SafeCode",
    "SegmentPromotionGateV1",
    "TransitionKind",
    "TransitionState",
    "supports",
]
