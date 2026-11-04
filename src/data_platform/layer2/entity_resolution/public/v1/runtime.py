"""Runtime policy, schema-assignment and promotion contracts for L2-M05."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

from .common import BasisPoints, CandidateKind, EntityType, RelationType


class ResolutionPolicyState(StrEnum):
    DRAFT = "DRAFT"
    CALIBRATING = "CALIBRATING"
    REVIEW_ONLY = "REVIEW_ONLY"
    AUTO_LINK_PROMOTED = "AUTO_LINK_PROMOTED"
    RETIRED = "RETIRED"
    REJECTED = "REJECTED"


class ResolutionFieldRole(StrEnum):
    TRUSTED_IDENTIFIER = "TRUSTED_IDENTIFIER"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    NAME = "NAME"
    ADDRESS = "ADDRESS"
    DATE_OF_BIRTH = "DATE_OF_BIRTH"
    ORDER_NUMBER = "ORDER_NUMBER"
    TICKET_NUMBER = "TICKET_NUMBER"
    CUSTOMER_REFERENCE = "CUSTOMER_REFERENCE"
    ORDER_REFERENCE = "ORDER_REFERENCE"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    EVENT_TIME = "EVENT_TIME"
    AMOUNT = "AMOUNT"
    CURRENCY = "CURRENCY"
    SUBJECT = "SUBJECT"
    MENTION_KEY = "MENTION_KEY"


class ResolutionFieldBindingV1(StrictContract):
    role: ResolutionFieldRole
    canonical_path: str = Field(min_length=1, max_length=512)
    feature_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    block_code: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    weight_bp: BasisPoints = 0
    trusted: bool = False
    minimum_evidence: bool = False


class RelationRuleV1(StrictContract):
    relation_type: RelationType
    source_type: EntityType
    target_type: EntityType
    source_role: ResolutionFieldRole
    target_role: ResolutionFieldRole
    review_required: bool = True


class EntitySchemaAssignmentV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    assignment_id: Sha256
    canonical_schema_id: str = Field(min_length=1, max_length=128)
    canonical_schema_version: str = Field(min_length=1, max_length=64)
    mapping_policy_id: str = Field(min_length=1, max_length=128)
    mapping_policy_version: str = Field(min_length=1, max_length=64)
    normalization_policy_root: Sha256 | None = None
    resolution_policy_id: str | None = Field(default=None, min_length=1, max_length=128)
    resolution_policy_version: str | None = Field(default=None, min_length=1, max_length=64)
    input_kind: str = Field(min_length=1, max_length=64)
    entity_type: EntityType
    segment_id: str = Field(min_length=1, max_length=128)
    source_id: str = Field(default="*", min_length=1, max_length=128)
    asset_id: str = Field(default="*", min_length=1, max_length=128)
    trust_segment: str = Field(default="DEFAULT", min_length=1, max_length=128)
    source_trust_rank: int = Field(default=0, ge=0, le=10_000)
    field_bindings: tuple[ResolutionFieldBindingV1, ...] = Field(min_length=1)
    relation_rules: tuple[RelationRuleV1, ...] = ()
    assignment_checksum: Sha256

    @model_validator(mode="after")
    def bindings_are_unique(self) -> "EntitySchemaAssignmentV1":
        roles = [item.role for item in self.field_bindings]
        paths = [item.canonical_path for item in self.field_bindings]
        if len(roles) != len(set(roles)) or len(paths) != len(set(paths)):
            raise ValueError("schema field bindings must have unique roles and paths")
        if (self.resolution_policy_id is None) != (self.resolution_policy_version is None):
            raise ValueError("resolution policy identity and version must be assigned together")
        return self


class ResolutionPolicyRecordV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    identity: Sha256
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_checksum: Sha256
    state: ResolutionPolicyState
    predecessor_checksum: Sha256 | None = None
    feature_weights: tuple[tuple[str, BasisPoints], ...] = ()
    minimum_evidence_roles: tuple[ResolutionFieldRole, ...] = ()
    allowed_candidate_kinds: tuple[CandidateKind, ...] = (CandidateKind.SAME_ENTITY,)
    created_by: str = Field(default="system", min_length=1, max_length=128)
    change_reason: str = Field(default="initial registration", min_length=1, max_length=512)
    effective_from: datetime | None = None
    effective_to: datetime | None = None

    @model_validator(mode="after")
    def effective_window_is_valid(self) -> "ResolutionPolicyRecordV1":
        for value in (self.effective_from, self.effective_to):
            if value is not None and (value.tzinfo is None or value.utcoffset() is None):
                raise ValueError("policy effective timestamps must be timezone-aware")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("policy effective window is reversed")
        if self.effective_from is not None:
            object.__setattr__(self, "effective_from", self.effective_from.astimezone(UTC))
        if self.effective_to is not None:
            object.__setattr__(self, "effective_to", self.effective_to.astimezone(UTC))
        return self


class SegmentPromotionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    promotion_id: Sha256
    segment_id: str = Field(min_length=1, max_length=128)
    policy_checksum: Sha256
    evaluation_checksum: Sha256
    state: Literal["PROMOTED", "REVIEW_ONLY", "REJECTED"]
    operator_id: str = Field(min_length=1, max_length=128)
    promotion_checksum: Sha256


__all__ = [
    "EntitySchemaAssignmentV1",
    "RelationRuleV1",
    "ResolutionFieldBindingV1",
    "ResolutionFieldRole",
    "ResolutionPolicyRecordV1",
    "ResolutionPolicyState",
    "SegmentPromotionV1",
]
