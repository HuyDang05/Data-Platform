"""Exact paged entity-resolution readers for M06 and M08."""

from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m08_quality_review.public.v1 import ReviewRequirementV1

from .entities import CanonicalEntitySnapshotV2
from .members import EntityMembershipV2, ExactEntityMemberRefV2, UpstreamEntityRelationRefV2


class EntityResolutionBatchReferenceV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["ENTITY_RESOLUTION_BATCH_REFERENCE"] = "ENTITY_RESOLUTION_BATCH_REFERENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    state: Literal["SEALED"] = "SEALED"
    member_count: int = Field(ge=0)
    membership_count: int = Field(ge=0)
    snapshot_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    review_requirement_count: int = Field(ge=0)
    root_checksum: Sha256
    terminal_checkpoint_checksum: Sha256


class EntityResolutionBatchReadRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["READ_ENTITY_RESOLUTION_BATCH"] = "READ_ENTITY_RESOLUTION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M06", "L2-M08", "L3-M01", "L3-M03", "L3-M04"]
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)


class EntityResolutionBatchPageV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["ENTITY_RESOLUTION_BATCH_PAGE"] = "ENTITY_RESOLUTION_BATCH_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    members: tuple[ExactEntityMemberRefV2, ...] = Field(default=(), max_length=500)
    memberships: tuple[EntityMembershipV2, ...] = Field(default=(), max_length=500)
    snapshots: tuple[CanonicalEntitySnapshotV2, ...] = Field(default=(), max_length=500)
    relations: tuple[UpstreamEntityRelationRefV2, ...] = Field(default=(), max_length=500)
    review_requirements: tuple[ReviewRequirementV1, ...] = Field(default=(), max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256

    @model_validator(mode="after")
    def tenants_match(self) -> Self:
        collections = (
            self.members,
            self.memberships,
            self.snapshots,
            self.relations,
            self.review_requirements,
        )
        if any(
            item.organization_id != self.organization_id
            for collection in collections
            for item in collection
        ):
            raise ValueError("entity resolution page organization mismatch")
        return self


class ExactEntityLookupRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    object_kind: Literal["MEMBER", "ENTITY_SNAPSHOT", "RELATION"]
    object_id: str = Field(min_length=1, max_length=512)
    object_checksum: Sha256


class EntityResolutionBatchReaderV2(Protocol):
    def resolve(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2: ...

    def read_page(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2: ...

    def lookup_exact(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2: ...


__all__ = [
    "EntityResolutionBatchPageV2",
    "EntityResolutionBatchReadRequestV2",
    "EntityResolutionBatchReaderV2",
    "EntityResolutionBatchReferenceV2",
    "ExactEntityLookupRequestV2",
]
