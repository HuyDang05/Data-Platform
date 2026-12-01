"""Public-only Layer 2 materialization reader ports."""

from typing import Protocol

from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    SemanticArtifactReadRequestV1,
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
    SemanticBatchReadRequestV1,
)


class EntityMaterializationReader(Protocol):
    def read_page(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2: ...


class SemanticMaterializationReader(Protocol):
    def read_page(self, request: SemanticBatchReadRequestV1) -> SemanticBatchPageV1: ...

    def read_artifact(
        self, request: SemanticArtifactReadRequestV1
    ) -> SemanticArtifactReadResponseV1: ...


__all__ = ["EntityMaterializationReader", "SemanticMaterializationReader"]
