"""Capability-gated Layer 3 composition; Layer 2 publication remains independent."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer3_storage.m01_curated_store.composition import (
    CuratedStoreComposition,
    compose_curated_store,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationPort
from data_platform.layer3_storage.m02_vector_index.composition import VectorIndexComposition
from data_platform.layer3_storage.m03_knowledge_graph.composition import (
    KnowledgeGraphComposition,
    KnowledgeGraphStatus,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import (
    MetadataLineageComposition,
    MetadataLineageStatus,
)
from data_platform.layer3_storage.wiring.materialization import MaterializationRouter

Layer3Status = Literal["NOT_CONFIGURED", "WAITING_FOR_L3_M04", "AVAILABLE"]


@dataclass(frozen=True, slots=True)
class Layer3Composition:
    status: Layer3Status
    curated_store: CuratedStoreComposition | None = None
    materialization: MaterializationRouter | None = None
    vector_status: Layer3Status = "NOT_CONFIGURED"
    vector_index: VectorIndexComposition | None = None
    graph_status: KnowledgeGraphStatus = "NOT_CONFIGURED"
    knowledge_graph: KnowledgeGraphComposition | None = None
    catalog_status: MetadataLineageStatus = "NOT_CONFIGURED"
    metadata_lineage: MetadataLineageComposition | None = None


def _vector_status(
    settings: EnvironmentConfiguration, vector_index: VectorIndexComposition | None
) -> Layer3Status:
    if not settings.enable_layer3_vector_runtime:
        return "NOT_CONFIGURED"
    # M02 needs L3-M04 authority (references, checkpoint, completed receipt); never fabricated.
    return "WAITING_FOR_L3_M04" if vector_index is None else "AVAILABLE"


def build_layer3_composition(
    *,
    settings: EnvironmentConfiguration,
    session_factory: sessionmaker[Session],
    reference_validation: ReferenceValidationPort | None = None,
    cursor_signing_key: bytes | None = None,
    vector_index: VectorIndexComposition | None = None,
    knowledge_graph: KnowledgeGraphComposition | None = None,
    metadata_lineage: MetadataLineageComposition | None = None,
) -> Layer3Composition:
    vector_status = _vector_status(settings, vector_index)
    vector = vector_index if vector_status == "AVAILABLE" else None
    graph_status: KnowledgeGraphStatus = (
        "NOT_CONFIGURED"
        if not settings.enable_layer3_graph_runtime
        else "WAITING_FOR_L3_M04"
        if knowledge_graph is None
        else knowledge_graph.status
    )
    graph = knowledge_graph if graph_status == "AVAILABLE" else None
    catalog_status: MetadataLineageStatus = (
        "NOT_CONFIGURED" if metadata_lineage is None else metadata_lineage.status
    )
    if not settings.enable_layer3_curated_runtime:
        return Layer3Composition(
            "NOT_CONFIGURED",
            vector_status=vector_status,
            vector_index=vector,
            graph_status=graph_status,
            knowledge_graph=graph,
            catalog_status=catalog_status,
            metadata_lineage=metadata_lineage,
        )
    if reference_validation is None or cursor_signing_key is None:
        return Layer3Composition(
            "WAITING_FOR_L3_M04",
            vector_status=vector_status,
            vector_index=vector,
            graph_status=graph_status,
            knowledge_graph=graph,
            catalog_status=catalog_status,
            metadata_lineage=metadata_lineage,
        )
    store = compose_curated_store(
        session_factory=session_factory,
        reference_validation=reference_validation,
        cursor_signing_key=cursor_signing_key,
        read_statement_timeout_seconds=settings.layer3_curated_statement_timeout_seconds,
    )
    return Layer3Composition(
        "AVAILABLE",
        store,
        MaterializationRouter(store.write),
        vector_status=vector_status,
        vector_index=vector,
        graph_status=graph_status,
        knowledge_graph=graph,
        catalog_status=catalog_status,
        metadata_lineage=metadata_lineage,
    )


__all__ = ["Layer3Composition", "Layer3Status", "build_layer3_composition"]
