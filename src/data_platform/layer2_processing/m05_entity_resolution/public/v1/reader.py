"""Complete-only L2-M05 batch reader contracts."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .decisions import EntityLinkDecisionV1
from .entities import CanonicalEntitySnapshotV1, EntityRelationV1, EntityTransitionV1
from .evaluation import EntityResolutionEvaluationV1


class EntityResolutionBatchReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RESOLUTION_BATCH_REFERENCE"] = "ENTITY_RESOLUTION_BATCH_REFERENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    decision_count: int = Field(ge=0)
    entity_snapshot_count: int = Field(ge=0)
    relation_count: int = Field(ge=0)
    transition_count: int = Field(default=0, ge=0)
    evaluation_count: int = Field(default=0, ge=0)
    root_checksum: Sha256
    terminal_checkpoint_id: UUID


class EntityResolutionBatchReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READ_ENTITY_RESOLUTION_BATCH"] = "READ_ENTITY_RESOLUTION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M06", "L2-M08", "L5-MANAGEMENT"]
    batch_id: UUID
    root_checksum: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)


class EntityResolutionBatchPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_RESOLUTION_BATCH_PAGE"] = "ENTITY_RESOLUTION_BATCH_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    root_checksum: Sha256
    decisions: tuple[EntityLinkDecisionV1, ...] = Field(max_length=500)
    snapshots: tuple[CanonicalEntitySnapshotV1, ...] = Field(max_length=500)
    relations: tuple[EntityRelationV1, ...] = Field(max_length=500)
    transitions: tuple[EntityTransitionV1, ...] = Field(default=(), max_length=500)
    evaluations: tuple[EntityResolutionEvaluationV1, ...] = Field(default=(), max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256


class EntityResolutionBatchReaderV1(Protocol):
    def read_page(
        self, request: EntityResolutionBatchReadRequestV1
    ) -> EntityResolutionBatchPageV1: ...


__all__ = [
    "EntityResolutionBatchPageV1",
    "EntityResolutionBatchReadRequestV1",
    "EntityResolutionBatchReaderV1",
    "EntityResolutionBatchReferenceV1",
]
