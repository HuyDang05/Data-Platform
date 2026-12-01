"""Exact member, membership and upstream relation references."""

from typing import Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1

from ..v1.common import EntityType, RelationType


class ExactEntityMemberRefV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    logical_member_id: Sha256
    member_version_id: Sha256
    entity_type: EntityType
    normalized_output: ExactRefV1
    evidence_root: Sha256
    member_checksum: Sha256

    @model_validator(mode="after")
    def exact_upstream_owner(self) -> Self:
        if (
            self.normalized_output.owner != "L2-M04"
            or self.normalized_output.organization_id != self.organization_id
        ):
            raise ValueError("member must bind an exact M04 output in the same organization")
        return self


class EntityMembershipV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=512)
    snapshot_id: Sha256
    member: ExactEntityMemberRefV2
    decision_id: Sha256
    state: Literal["ACTIVE", "SUPERSEDED"]
    membership_checksum: Sha256

    @model_validator(mode="after")
    def tenant_matches(self) -> Self:
        if self.member.organization_id != self.organization_id:
            raise ValueError("membership organization mismatch")
        return self


class UpstreamEntityRelationRefV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    relation_id: Sha256
    relation_type: RelationType
    source_entity_id: str = Field(min_length=1, max_length=512)
    target_entity_id: str = Field(min_length=1, max_length=512)
    evidence_root: Sha256
    relation_checksum: Sha256


__all__ = [
    "EntityMembershipV2",
    "ExactEntityMemberRefV2",
    "UpstreamEntityRelationRefV2",
]
