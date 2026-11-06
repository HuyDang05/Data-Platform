"""Explicit, profile-aware M06 composition without global auto-mount."""

from dataclasses import dataclass

from data_platform.layer2.semantic_enrichment.application.commands.consume_step import (
    ConsumeSemanticStep,
)
from data_platform.layer2.semantic_enrichment.application.queries.read_semantics import (
    ReadSemantics,
)
from data_platform.layer2.semantic_enrichment.ports.persistence import UnitOfWorkFactory
from data_platform.layer2.semantic_enrichment.ports.policies import PolicyRegistryPort
from data_platform.layer2.semantic_enrichment.ports.upstream import (
    EntityReaderPort,
    NormalizationReaderPort,
)
from data_platform.layer2.semantic_enrichment.public.v1.reader import SemanticBatchReader
from data_platform.layer2.semantic_enrichment.public.v1.registry import SemanticCapabilityRegistry


@dataclass(frozen=True, slots=True)
class SemanticEnrichmentRuntime:
    uow_factory: UnitOfWorkFactory
    normalization: NormalizationReaderPort
    entities: EntityReaderPort | None
    registry: PolicyRegistryPort
    consume: ConsumeSemanticStep
    reader: SemanticBatchReader
    capabilities: SemanticCapabilityRegistry
    model_enabled: bool


def build_semantic_enrichment_runtime(
    *,
    uow_factory: UnitOfWorkFactory,
    normalization: NormalizationReaderPort,
    registry: PolicyRegistryPort,
    entities: EntityReaderPort | None = None,
    model_enabled: bool = False,
) -> SemanticEnrichmentRuntime:
    return SemanticEnrichmentRuntime(
        uow_factory,
        normalization,
        entities,
        registry,
        ConsumeSemanticStep(uow_factory),
        SemanticBatchReader(ReadSemantics(uow_factory)),
        SemanticCapabilityRegistry(registry),
        model_enabled,
    )


__all__ = ["SemanticEnrichmentRuntime", "build_semantic_enrichment_runtime"]
