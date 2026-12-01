"""Public-contract-only upstream readers."""

from typing import Protocol

from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    NormalizationBatchPageV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceV2,
    NormalizationBatchResolveRequestV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
    EntityResolutionBatchReferenceV2,
    ExactEntityLookupRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)


class NormalizationReaderPort(Protocol):
    def resolve(
        self, request: NormalizationBatchResolveRequestV2
    ) -> NormalizationBatchReferenceV2: ...

    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2: ...


class EntityReaderPort(Protocol):
    def resolve(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2: ...

    def read_page(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2: ...

    def lookup_exact(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2: ...


__all__ = ["EntityReaderPort", "NormalizationReaderPort"]
