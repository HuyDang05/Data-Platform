"""Deterministic graph evidence candidates."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .errors import IntegrityError
from .topology import AdmittedEdge, GraphNode, GraphPath
from .values import EvidenceCompleteness


@dataclass(frozen=True, slots=True)
class GraphCandidate:
    candidate_id: str
    nodes: tuple[GraphNode, ...]
    edges: tuple[AdmittedEdge, ...]
    evidence_completeness: EvidenceCompleteness

    @property
    def identity(self) -> tuple[tuple[str, ...], tuple[tuple[str, int, str], ...]]:
        return (
            tuple(node.stable_id for node in self.nodes),
            tuple(item.edge.identity for item in self.edges),
        )


def candidate_from_path(path: GraphPath) -> GraphCandidate:
    admitted = path.admit()
    identity = "|".join(
        [*(node.stable_id for node in path.nodes)]
        + [
            f"{item.edge.relation_id}:{item.edge.relation_version}:{item.edge.relation_checksum}"
            for item in admitted
        ]
    )
    candidate_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    node_pointers = all(node.evidence_reference_ids for node in path.nodes)
    edge_pointers = all(item.edge.evidence_reference_ids for item in admitted)
    if node_pointers and edge_pointers:
        completeness = EvidenceCompleteness.COMPLETE
    elif node_pointers:
        completeness = EvidenceCompleteness.EDGE_POINTER_MISSING
    else:
        completeness = EvidenceCompleteness.LINEAGE_PENDING
    return GraphCandidate(candidate_id, path.nodes, admitted, completeness)


def deduplicate(candidates: tuple[GraphCandidate, ...]) -> tuple[GraphCandidate, ...]:
    seen: dict[tuple[tuple[str, ...], tuple[tuple[str, int, str], ...]], GraphCandidate] = {}
    ids: dict[str, tuple[tuple[str, ...], tuple[tuple[str, int, str], ...]]] = {}
    for candidate in candidates:
        existing_identity = ids.get(candidate.candidate_id)
        if existing_identity is not None and existing_identity != candidate.identity:
            raise IntegrityError()
        ids[candidate.candidate_id] = candidate.identity
        current = seen.get(candidate.identity)
        if current is not None and current != candidate:
            raise IntegrityError()
        seen.setdefault(candidate.identity, candidate)
    return tuple(seen.values())


__all__ = ["GraphCandidate", "candidate_from_path", "deduplicate"]
