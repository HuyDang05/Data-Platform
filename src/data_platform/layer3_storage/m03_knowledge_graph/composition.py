"""Capability-gated L3-M03 composition root."""

from dataclasses import dataclass
from typing import Literal

from data_platform.layer3_storage.m03_knowledge_graph.application import (
    ApplyGraphVisibility,
    MaterializeGraphPage,
    ReadGraphNeighbors,
    ReadGraphPath,
    ReconcileGraphArtifact,
)
from data_platform.layer3_storage.m03_knowledge_graph.ports import (
    GraphRepository,
    MetadataAuthority,
)

KnowledgeGraphStatus = Literal[
    "NOT_CONFIGURED", "WAITING_FOR_L3_M04", "GRAPH_UNAVAILABLE", "AVAILABLE"
]


@dataclass(frozen=True, slots=True)
class KnowledgeGraphComposition:
    status: KnowledgeGraphStatus
    materialize: MaterializeGraphPage | None = None
    reconcile: ReconcileGraphArtifact | None = None
    visibility: ApplyGraphVisibility | None = None
    neighbors: ReadGraphNeighbors | None = None
    paths: ReadGraphPath | None = None
    metadata: MetadataAuthority | None = None


def compose_knowledge_graph(
    *,
    enabled: bool,
    repository: GraphRepository | None,
    metadata: MetadataAuthority | None,
) -> KnowledgeGraphComposition:
    if not enabled:
        return KnowledgeGraphComposition("NOT_CONFIGURED")
    if metadata is None:
        return KnowledgeGraphComposition("WAITING_FOR_L3_M04")
    if repository is None:
        return KnowledgeGraphComposition("GRAPH_UNAVAILABLE", metadata=metadata)
    return KnowledgeGraphComposition(
        "AVAILABLE",
        materialize=MaterializeGraphPage(repository),
        reconcile=ReconcileGraphArtifact(repository),
        visibility=ApplyGraphVisibility(repository),
        neighbors=ReadGraphNeighbors(repository),
        paths=ReadGraphPath(repository),
        metadata=metadata,
    )


__all__ = ["KnowledgeGraphComposition", "KnowledgeGraphStatus", "compose_knowledge_graph"]
