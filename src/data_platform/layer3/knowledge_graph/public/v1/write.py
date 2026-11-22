"""Bounded, idempotent graph page write contract."""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from .common import (
    MAX_PAGE_ITEMS,
    EntityType,
    EvidencePointerV1,
    NonEmptyString,
    OrganizationId,
    ReferenceValidationReceiptV1,
    RelationType,
    SafeErrorV1,
    Sha256,
    StrictContract,
)


class GraphEntityV1(StrictContract):
    stable_id: NonEmptyString
    entity_type: EntityType
    snapshot_id: NonEmptyString
    snapshot_version: int = Field(ge=1)
    snapshot_checksum: Sha256
    materialized_checksum: Sha256
    evidence: EvidencePointerV1


class GraphRelationV1(StrictContract):
    relation_id: NonEmptyString
    relation_version: int = Field(ge=1)
    relation_checksum: Sha256
    relation_type: RelationType
    source_stable_id: NonEmptyString
    source_type: EntityType
    target_stable_id: NonEmptyString
    target_type: EntityType
    materialized_checksum: Sha256
    evidence: EvidencePointerV1


class GraphDeferredRelationV1(StrictContract):
    """A relation with an endpoint outside its source batch.

    It is stored with the manifest and resolved when the manifest is activated, once every batch
    of the manifest is materialized: it becomes a relation if both endpoints are members of the
    manifest with an allowed type pair, otherwise it is recorded as skipped (never coerced).
    """

    relation_id: NonEmptyString
    relation_version: int = Field(ge=1)
    relation_checksum: Sha256
    relation_type: RelationType
    source_stable_id: NonEmptyString
    target_stable_id: NonEmptyString
    materialized_checksum: Sha256
    evidence: EvidencePointerV1


class SemanticBindingV1(StrictContract):
    artifact_id: NonEmptyString
    logical_id: NonEmptyString
    version: int = Field(ge=1)
    checksum: Sha256
    disposition: Literal["ACCEPTED"] = "ACCEPTED"
    mapping_id: NonEmptyString
    mapping_version: int = Field(ge=1)
    mapping_root: Sha256
    upstream_relation: NonEmptyString | None = None
    evidence: EvidencePointerV1


class GraphWritePageV1(StrictContract):
    contract: Literal["data-platform.l3.m03.graph-write.v1"] = "data-platform.l3.m03.graph-write.v1"
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    route_id: NonEmptyString
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    artifact_id: NonEmptyString
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    owner_root: Sha256
    page_key: NonEmptyString
    page_checksum: Sha256
    idempotency_key: NonEmptyString
    reference_receipt: ReferenceValidationReceiptV1
    entities: tuple[GraphEntityV1, ...] = Field(default=(), max_length=MAX_PAGE_ITEMS)
    relations: tuple[GraphRelationV1, ...] = Field(default=(), max_length=MAX_PAGE_ITEMS)
    semantic_bindings: tuple[SemanticBindingV1, ...] = Field(default=(), max_length=MAX_PAGE_ITEMS)
    deferred_relations: tuple[GraphDeferredRelationV1, ...] = Field(
        default=(), max_length=MAX_PAGE_ITEMS
    )

    @property
    def item_count(self) -> int:
        return (
            len(self.entities)
            + len(self.relations)
            + len(self.semantic_bindings)
            + len(self.deferred_relations)
        )

    @model_validator(mode="after")
    def complete_and_bounded(self) -> Self:
        if not 1 <= self.item_count <= 500:
            raise ValueError("graph page must contain 1-500 items")
        entity_types = {item.stable_id: item.entity_type for item in self.entities}
        if len(entity_types) != len(self.entities):
            raise ValueError("entity stable ids must be unique within a page")
        for relation in self.relations:
            if entity_types.get(relation.source_stable_id) != relation.source_type:
                raise ValueError("relation source must resolve to the same-page typed endpoint")
            if entity_types.get(relation.target_stable_id) != relation.target_type:
                raise ValueError("relation target must resolve to the same-page typed endpoint")
        return self


class GraphPageReceiptV1(StrictContract):
    organization_id: OrganizationId
    route_id: NonEmptyString
    page_key: NonEmptyString
    page_checksum: Sha256
    graph_root: Sha256
    accepted_count: int = Field(ge=0)
    inserted_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)


class GraphWriteResultV1(StrictContract):
    status: Literal["INSERTED", "UNCHANGED", "REJECTED", "CONFLICT"]
    receipt: GraphPageReceiptV1 | None = None
    error: SafeErrorV1 | None = None

    @model_validator(mode="after")
    def result_shape(self) -> Self:
        if (self.status in {"INSERTED", "UNCHANGED"}) != (self.receipt is not None):
            raise ValueError("successful results require exactly one receipt")
        if (self.status in {"REJECTED", "CONFLICT"}) != (self.error is not None):
            raise ValueError("failed results require exactly one safe error")
        return self


class GraphWritePortV1(Protocol):
    def write_page(self, page: GraphWritePageV1) -> GraphWriteResultV1: ...


__all__ = [
    "GraphDeferredRelationV1",
    "GraphEntityV1",
    "GraphPageReceiptV1",
    "GraphRelationV1",
    "GraphWritePageV1",
    "GraphWritePortV1",
    "GraphWriteResultV1",
    "SemanticBindingV1",
]
