"""Explicit, profile-aware M06 composition without global auto-mount."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from data_platform.layer2.semantic_enrichment.application.commands.consume_step import (
    ConsumeSemanticStep,
)
from data_platform.layer2.semantic_enrichment.application.commands.execute_step import (
    ExecuteSemanticStep,
)
from data_platform.layer2.semantic_enrichment.application.model_assist import ModelAssist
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
    #: End-to-end RULE_ONLY step execution (requires the M05 V2 reader).
    execute: ExecuteSemanticStep | None = None


def build_semantic_enrichment_runtime(
    *,
    uow_factory: UnitOfWorkFactory,
    normalization: NormalizationReaderPort,
    registry: PolicyRegistryPort,
    entities: EntityReaderPort | None = None,
    model_enabled: bool = False,
    clock: Callable[[], datetime] | None = None,
    assist: ModelAssist | None = None,
) -> SemanticEnrichmentRuntime:
    execute = None
    if entities is not None and callable(getattr(registry, "document", None)):
        execute = ExecuteSemanticStep(
            uow_factory, normalization, entities, registry, clock=clock, assist=assist
        )
    model_enabled = model_enabled or assist is not None
    return SemanticEnrichmentRuntime(
        uow_factory,
        normalization,
        entities,
        registry,
        ConsumeSemanticStep(uow_factory),
        SemanticBatchReader(ReadSemantics(uow_factory)),
        SemanticCapabilityRegistry(registry),
        model_enabled,
        execute,
    )


def semantic_registry_of(runtime: Any) -> Any:
    """The registry object (documents and current bindings) of a composed runtime."""
    return runtime.registry


__all__ = [
    "SemanticEnrichmentRuntime",
    "build_semantic_enrichment_runtime",
    "semantic_registry_of",
]
