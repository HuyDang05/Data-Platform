"""Typed graph topology admission and traversal orientation."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import IntegrityError
from .values import (
    EntityType,
    MembershipState,
    RelationType,
    TraversalOrientation,
    checksum,
    nonempty,
)

ENDPOINTS: dict[RelationType, tuple[EntityType, EntityType]] = {
    RelationType.PLACED: (EntityType.CUSTOMER, EntityType.ORDER),
    RelationType.RAISED_BY: (EntityType.TICKET_COMPLAINT, EntityType.CUSTOMER),
    RelationType.CONCERNS_ORDER: (EntityType.TICKET_COMPLAINT, EntityType.ORDER),
    RelationType.MENTIONS: (EntityType.DOCUMENT_MENTION, EntityType.CUSTOMER),
    RelationType.COREFERS_WITH: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
    RelationType.MENTIONS_POLICY: (EntityType.DOCUMENT_MENTION, EntityType.DOCUMENT_MENTION),
}


@dataclass(frozen=True, slots=True)
class GraphNode:
    stable_id: str
    entity_type: EntityType
    snapshot_checksum: str
    artifact_id: str
    artifact_checksum: str
    membership_state: MembershipState
    evidence_reference_ids: tuple[str, ...]
    artifact_version: int | None = None

    def __post_init__(self) -> None:
        nonempty(self.stable_id, "node stable_id")
        nonempty(self.artifact_id, "artifact_id")
        checksum(self.snapshot_checksum, "snapshot_checksum")
        checksum(self.artifact_checksum, "artifact_checksum")
        if self.artifact_version is not None and self.artifact_version < 1:
            raise ValueError("artifact_version must be positive")
        if len(self.evidence_reference_ids) != len(set(self.evidence_reference_ids)):
            raise ValueError("node evidence references must be unique")


@dataclass(frozen=True, slots=True)
class StoredEdge:
    relation_id: str
    relation_type: RelationType
    relation_version: int
    relation_checksum: str
    source_stable_id: str
    source_type: EntityType
    target_stable_id: str
    target_type: EntityType
    membership_state: MembershipState
    evidence_reference_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        nonempty(self.relation_id, "relation_id")
        if self.relation_version < 1:
            raise ValueError("relation_version must be positive")
        checksum(self.relation_checksum, "relation_checksum")
        expected = ENDPOINTS[self.relation_type]
        if (self.source_type, self.target_type) != expected:
            raise IntegrityError()
        if len(self.evidence_reference_ids) != len(set(self.evidence_reference_ids)):
            raise ValueError("edge evidence references must be unique")

    @property
    def identity(self) -> tuple[str, int, str]:
        return (self.relation_id, self.relation_version, self.relation_checksum)


@dataclass(frozen=True, slots=True)
class AdmittedEdge:
    edge: StoredEdge
    traversal_orientation: TraversalOrientation


@dataclass(frozen=True, slots=True)
class GraphPath:
    nodes: tuple[GraphNode, ...]
    edges: tuple[StoredEdge, ...]

    def admit(self) -> tuple[AdmittedEdge, ...]:
        if not 1 <= len(self.edges) <= 3 or len(self.nodes) != len(self.edges) + 1:
            raise IntegrityError()
        if len({node.stable_id for node in self.nodes}) != len(self.nodes):
            raise IntegrityError()
        admitted: list[AdmittedEdge] = []
        for index, edge in enumerate(self.edges):
            left = self.nodes[index]
            right = self.nodes[index + 1]
            if (left.stable_id, right.stable_id) == (
                edge.source_stable_id,
                edge.target_stable_id,
            ):
                orientation = TraversalOrientation.FORWARD
            elif (left.stable_id, right.stable_id) == (
                edge.target_stable_id,
                edge.source_stable_id,
            ):
                orientation = TraversalOrientation.REVERSE
            else:
                raise IntegrityError()
            node_types = {left.stable_id: left.entity_type, right.stable_id: right.entity_type}
            if node_types[edge.source_stable_id] is not edge.source_type:
                raise IntegrityError()
            if node_types[edge.target_stable_id] is not edge.target_type:
                raise IntegrityError()
            admitted.append(AdmittedEdge(edge, orientation))
        return tuple(admitted)


__all__ = ["ENDPOINTS", "AdmittedEdge", "GraphNode", "GraphPath", "StoredEdge"]
