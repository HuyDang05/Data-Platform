"""Read exact M05 V2 batches and objects without inference."""

from typing import Protocol

from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
    EntityResolutionBatchReferenceV2,
    ExactEntityLookupRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)


class ResolutionReaderV2Store(Protocol):
    def get_batch_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2 | None: ...

    def read_page_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2 | None: ...

    def lookup_exact_v2(
        self, request: ExactEntityLookupRequestV2
    ) -> (
        ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2 | None
    ): ...


class ReadResolutionV2:
    def __init__(self, store: ResolutionReaderV2Store) -> None:
        self._store = store

    def resolve(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2:
        value = self._store.get_batch_v2(request)
        if (
            value is None
            or value.organization_id != request.organization_id
            or value.batch_version != request.batch_version
            or value.root_checksum != request.root_checksum
            or value.state != "SEALED"
        ):
            raise ValueError("entity resolution batch cannot be resolved exactly")
        return value

    def read_page(self, request: EntityResolutionBatchReadRequestV2) -> EntityResolutionBatchPageV2:
        self.resolve(request)
        value = self._store.read_page_v2(request)
        if value is None or value.root_checksum != request.root_checksum:
            raise ValueError("entity resolution page cannot be resolved exactly")
        return value

    def lookup_exact(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2:
        value = self._store.lookup_exact_v2(request)
        if value is None or value.organization_id != request.organization_id:
            raise ValueError("entity resolution object cannot be resolved exactly")
        checksum = getattr(
            value,
            {
                "MEMBER": "member_checksum",
                "ENTITY_SNAPSHOT": "snapshot_checksum",
                "RELATION": "relation_checksum",
            }[request.object_kind],
        )
        if checksum != request.object_checksum:
            raise ValueError("entity resolution object checksum mismatch")
        return value


__all__ = ["ReadResolutionV2", "ResolutionReaderV2Store"]
