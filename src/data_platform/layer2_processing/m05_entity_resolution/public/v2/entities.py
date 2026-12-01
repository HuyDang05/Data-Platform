"""Exact entity snapshots that preserve M05 identity ownership."""

from typing import Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1

from ..v1.common import EntityType
from .members import EntityMembershipV2, UpstreamEntityRelationRefV2


class CanonicalAttributeBindingV2(StrictContract):
    canonical_path: str = Field(min_length=1, max_length=512)
    normalized_value: ExactRefV1
    evidence_refs: tuple[ExactRefV1, ...] = Field(min_length=1, max_length=32)
    selection_policy_root: Sha256
    attribute_checksum: Sha256

    @model_validator(mode="after")
    def value_is_m04_owned(self) -> Self:
        refs = (self.normalized_value, *self.evidence_refs)
        if self.normalized_value.owner != "L2-M04":
            raise ValueError("canonical attribute value must remain an exact M04 reference")
        if any(ref.organization_id != self.normalized_value.organization_id for ref in refs):
            raise ValueError("canonical attribute references must share an organization")
        return self


class CanonicalEntitySnapshotV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["CANONICAL_ENTITY_SNAPSHOT"] = "CANONICAL_ENTITY_SNAPSHOT"
    organization_id: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=512)
    entity_type: EntityType
    snapshot_id: Sha256
    snapshot_version: int = Field(ge=1)
    memberships: tuple[EntityMembershipV2, ...] = Field(min_length=1, max_length=500)
    attributes: tuple[CanonicalAttributeBindingV2, ...] = Field(default=(), max_length=500)
    relations: tuple[UpstreamEntityRelationRefV2, ...] = Field(default=(), max_length=500)
    policy_checksum: Sha256
    predecessor_snapshot_id: Sha256 | None = None
    snapshot_checksum: Sha256

    @model_validator(mode="after")
    def exact_members(self) -> Self:
        if any(item.organization_id != self.organization_id for item in self.memberships):
            raise ValueError("snapshot membership organization mismatch")
        member_ids = [item.member.member_version_id for item in self.memberships]
        if len(set(member_ids)) != len(member_ids):
            raise ValueError("snapshot members must be unique")
        if any(item.organization_id != self.organization_id for item in self.relations):
            raise ValueError("snapshot relation organization mismatch")
        return self


__all__ = ["CanonicalAttributeBindingV2", "CanonicalEntitySnapshotV2"]
