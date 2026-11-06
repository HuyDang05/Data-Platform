"""M06 adapters that depend only on public M04/M05 V2 contracts."""

from data_platform.layer2.cleaning_normalization.public.v2 import (
    NormalizationBatchPageV2,
    NormalizationBatchReaderV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceResolverV2,
    NormalizationBatchReferenceV2,
    NormalizationBatchResolveRequestV2,
)
from data_platform.layer2.entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReaderV2,
    EntityResolutionBatchReadRequestV2,
    EntityResolutionBatchReferenceV2,
    ExactEntityLookupRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)


class NormalizationPublicAdapter:
    def __init__(
        self, resolver: NormalizationBatchReferenceResolverV2, reader: NormalizationBatchReaderV2
    ) -> None:
        self._resolver, self._reader = resolver, reader

    def resolve(self, request: NormalizationBatchResolveRequestV2) -> NormalizationBatchReferenceV2:
        value = self._resolver.resolve(request)
        if (
            value.organization_id != request.organization_id
            or value.root_checksum != request.root_checksum
        ):
            raise ValueError("normalization batch binding mismatch")
        return value

    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2:
        value = self._reader.read_page(request)
        if (
            value.organization_id != request.organization_id
            or value.root_checksum != request.root_checksum
        ):
            raise ValueError("normalization page binding mismatch")
        return value


class EntityPublicAdapter:
    def __init__(self, reader: EntityResolutionBatchReaderV2) -> None:
        self._reader = reader

    def resolve(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2:
        return self._reader.resolve(request)

    def read_page(self, request: EntityResolutionBatchReadRequestV2) -> EntityResolutionBatchPageV2:
        return self._reader.read_page(request)

    def lookup_exact(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2:
        return self._reader.lookup_exact(request)


__all__ = ["EntityPublicAdapter", "NormalizationPublicAdapter"]
