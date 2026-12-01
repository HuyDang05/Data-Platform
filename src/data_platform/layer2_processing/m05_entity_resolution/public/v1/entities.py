"""Canonical entity, relation and transition contracts."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import EntityType, RelationType, SafeCode


class MembershipState(StrEnum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"


class TransitionKind(StrEnum):
    ADD_MEMBER = "ADD_MEMBER"
    REMOVE_MEMBER = "REMOVE_MEMBER"
    MERGE = "MERGE"
    SPLIT = "SPLIT"
    CORRECTION = "CORRECTION"


class TransitionState(StrEnum):
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    APPLYING = "APPLYING"
    APPLIED = "APPLIED"


class CanonicalAttributeV1(StrictContract):
    canonical_path: str = Field(min_length=1, max_length=512)
    selected_evidence_id: Sha256
    contributor_evidence_ids: tuple[Sha256, ...] = Field(min_length=1)
    alternative_evidence_ids: tuple[Sha256, ...] = ()
    source_trust_rank: int = Field(ge=0)
    survivorship_rule_id: str = Field(min_length=1, max_length=128)
    survivorship_rule_version: str = Field(min_length=1, max_length=64)
    selection_reason: SafeCode
    attribute_checksum: Sha256


class EntityMembershipV1(StrictContract):
    entity_id: str = Field(min_length=1, max_length=512)
    snapshot_id: Sha256
    member_version_id: Sha256
    decision_id: Sha256
    state: MembershipState
    valid_from: datetime | None = None
    valid_to: datetime | None = None

    @field_validator("valid_from", "valid_to")
    @classmethod
    def aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("membership validity must be timezone-aware")
        return None if value is None else value.astimezone(UTC)


class CanonicalEntitySnapshotV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CANONICAL_ENTITY_SNAPSHOT"] = "CANONICAL_ENTITY_SNAPSHOT"
    organization_id: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=512)
    entity_type: EntityType
    snapshot_id: Sha256
    snapshot_version: int = Field(ge=1)
    member_version_ids: tuple[Sha256, ...] = Field(min_length=1)
    attributes: tuple[CanonicalAttributeV1, ...] = ()
    relation_ids: tuple[Sha256, ...] = ()
    policy_checksum: Sha256
    predecessor_snapshot_id: Sha256 | None = None
    transition_id: Sha256 | None = None
    snapshot_checksum: Sha256

    @model_validator(mode="after")
    def members_are_unique(self) -> "CanonicalEntitySnapshotV1":
        if len(set(self.member_version_ids)) != len(self.member_version_ids):
            raise ValueError("snapshot members must be unique")
        return self


class EntityRelationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RELATION"] = "ENTITY_RELATION"
    organization_id: str = Field(min_length=1, max_length=64)
    relation_id: Sha256
    relation_type: RelationType
    source_ref: str = Field(min_length=1, max_length=512)
    target_ref: str = Field(min_length=1, max_length=512)
    decision_id: Sha256
    evidence_root: Sha256
    predecessor_relation_id: Sha256 | None = None
    relation_checksum: Sha256


class EntityTransitionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_TRANSITION"] = "ENTITY_TRANSITION"
    organization_id: str = Field(min_length=1, max_length=64)
    transition_id: Sha256
    transition_kind: TransitionKind
    state: TransitionState
    source_snapshot_ids: tuple[Sha256, ...] = Field(min_length=1)
    anchor_member_version_id: Sha256
    added_member_ids: tuple[Sha256, ...] = ()
    removed_member_ids: tuple[Sha256, ...] = ()
    successor_snapshot_ids: tuple[Sha256, ...] = ()
    review_outcome_checksum: Sha256 | None = None
    conservation_checksum: Sha256
    transition_checksum: Sha256

    @model_validator(mode="after")
    def review_gates_cluster_restructure(self) -> "EntityTransitionV1":
        if (
            self.transition_kind in {TransitionKind.MERGE, TransitionKind.SPLIT}
            and self.state not in {TransitionState.PROPOSED, TransitionState.REJECTED}
            and self.review_outcome_checksum is None
        ):
            raise ValueError("merge/split application requires review outcome")
        return self


__all__ = [
    "CanonicalAttributeV1",
    "CanonicalEntitySnapshotV1",
    "EntityMembershipV1",
    "EntityRelationV1",
    "EntityTransitionV1",
    "MembershipState",
    "TransitionKind",
    "TransitionState",
]
