"""Verified lineage graph values and bounded traversal."""

from dataclasses import dataclass

from .references import ExactReference
from .values import AvailabilityValue, VersionRef, require_checksum, require_text


@dataclass(frozen=True, slots=True)
class SourceLocator:
    source_kind: str
    fields: tuple[tuple[str, AvailabilityValue], ...]

    def __post_init__(self) -> None:
        if len({name for name, _ in self.fields}) != len(self.fields):
            raise ValueError("locator fields must be unique")


@dataclass(frozen=True, slots=True)
class VerifiedLineageNode:
    reference: ExactReference
    producer: VersionRef
    organization_id: str
    scope_key: str
    manifest_id: str
    state: str = "VERIFIED"
    classification: str = "INTERNAL"


@dataclass(frozen=True, slots=True)
class VerifiedLineageEdge:
    edge_id: str
    kind: str
    from_ref: ExactReference
    to_ref: ExactReference
    checksum: str
    required: bool = True
    state: str = "VERIFIED"
    missing_reason: str | None = None

    def __post_init__(self) -> None:
        require_text(self.edge_id, "edge id")
        require_checksum(self.checksum, "edge checksum")
        if self.state == "VERIFIED" and self.missing_reason is not None:
            raise ValueError("verified edge cannot have a missing reason")


def validate_graph(
    nodes: tuple[VerifiedLineageNode, ...],
    edges: tuple[VerifiedLineageEdge, ...],
    *,
    organization_id: str,
    scope_key: str,
    manifest_id: str,
    max_edges: int,
) -> None:
    if len(edges) > max_edges:
        raise ValueError("edge budget exceeded")
    node_refs = {node.reference for node in nodes}
    if len(node_refs) != len(nodes):
        raise ValueError("duplicate exact node")
    for node in nodes:
        if (node.organization_id, node.scope_key, node.manifest_id) != (
            organization_id,
            scope_key,
            manifest_id,
        ):
            raise ValueError("cross-snapshot node")
    for edge in edges:
        if edge.from_ref not in node_refs or edge.to_ref not in node_refs:
            raise ValueError("orphan lineage edge")


__all__ = ["SourceLocator", "VerifiedLineageEdge", "VerifiedLineageNode", "validate_graph"]
