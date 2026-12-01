"""Candidate and deterministic fixed-point feature contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import BasisPoints, CandidateKind, RelationType


class FeatureAvailability(StrEnum):
    OBSERVED = "OBSERVED"
    MISSING = "MISSING"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class BlockAdmissionV1(StrictContract):
    block_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    block_version: str = Field(min_length=1, max_length=64)
    priority: int = Field(ge=0)
    evidence_root: Sha256


class EntityCandidateV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_CANDIDATE"] = "ENTITY_CANDIDATE"
    organization_id: str = Field(min_length=1, max_length=64)
    candidate_id: Sha256
    candidate_version: int = Field(ge=1)
    candidate_kind: CandidateKind
    relation_type: RelationType | None = None
    left_member_version_id: Sha256
    right_member_version_id: Sha256
    admitted_by: tuple[BlockAdmissionV1, ...] = Field(min_length=1, max_length=16)
    bounded_rank: int = Field(default=0, ge=0)
    policy_checksum: Sha256
    work_manifest_root: Sha256
    predecessor_candidate_id: Sha256 | None = None
    candidate_checksum: Sha256

    @model_validator(mode="after")
    def kind_is_exact(self) -> "EntityCandidateV1":
        if self.left_member_version_id == self.right_member_version_id:
            raise ValueError("candidate members must differ")
        if self.candidate_kind == CandidateKind.TYPED_RELATION and self.relation_type is None:
            raise ValueError("typed relation candidate requires relation type")
        if self.candidate_kind == CandidateKind.SAME_ENTITY and self.relation_type is not None:
            raise ValueError("same-entity candidate forbids relation type")
        return self


class CandidateFeatureV1(StrictContract):
    feature_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    feature_version: str = Field(min_length=1, max_length=64)
    availability: FeatureAvailability
    value_bp: BasisPoints | None = None
    categorical_value: str | None = Field(default=None, max_length=128)
    weight_bp: BasisPoints
    contribution: int = Field(ge=-100_000_000, le=100_000_000)
    evidence_root: Sha256

    @model_validator(mode="after")
    def feature_shape(self) -> "CandidateFeatureV1":
        if (self.value_bp is None) == (self.categorical_value is None):
            raise ValueError("feature requires exactly one value representation")
        if self.availability != FeatureAvailability.OBSERVED and self.contribution != 0:
            raise ValueError("unavailable feature contribution must be zero")
        return self


class CandidateFeatureVectorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CANDIDATE_FEATURE_VECTOR"] = "CANDIDATE_FEATURE_VECTOR"
    candidate_id: Sha256
    candidate_version: int = Field(ge=1)
    feature_profile_version: str = Field(min_length=1, max_length=64)
    features: tuple[CandidateFeatureV1, ...] = Field(max_length=256)
    fixed_denominator: int = Field(ge=1)
    rounding_rule: Literal["HALF_EVEN"] = "HALF_EVEN"
    pre_conflict_score_bp: BasisPoints
    feature_vector_checksum: Sha256


__all__ = [
    "BlockAdmissionV1",
    "CandidateFeatureV1",
    "CandidateFeatureVectorV1",
    "EntityCandidateV1",
    "FeatureAvailability",
]
