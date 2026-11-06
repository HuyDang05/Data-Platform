"""M05-owned exact V2 reader store and application facade."""

from data_platform.layer2.entity_resolution.application.queries.read_resolution_v2 import (
    ReadResolutionV2,
)
from data_platform.layer2.entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
    EntityResolutionBatchReferenceV2,
    ExactEntityLookupRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)


class InMemoryResolutionReaderV2Store:
    def __init__(self) -> None:
        self.batches: dict[tuple[str, str, int], EntityResolutionBatchReferenceV2] = {}
        self.pages: dict[tuple[str, str, int, str | None], EntityResolutionBatchPageV2] = {}
        self.objects: dict[
            tuple[str, str, str],
            ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2,
        ] = {}

    def put_batch(self, value: EntityResolutionBatchReferenceV2) -> None:
        self.batches[(value.organization_id, str(value.batch_id), value.batch_version)] = value

    def put_page(self, value: EntityResolutionBatchPageV2, cursor: str | None = None) -> None:
        self.pages[(value.organization_id, str(value.batch_id), value.batch_version, cursor)] = (
            value
        )
        for kind, values, identity in (
            ("MEMBER", value.members, "member_version_id"),
            ("ENTITY_SNAPSHOT", value.snapshots, "entity_snapshot_id"),
            ("RELATION", value.relations, "relation_id"),
        ):
            for item in values:
                self.objects[(value.organization_id, kind, str(getattr(item, identity)))] = item

    def get_batch_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2 | None:
        return self.batches.get(
            (request.organization_id, str(request.batch_id), request.batch_version)
        )

    def read_page_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2 | None:
        return self.pages.get(
            (request.organization_id, str(request.batch_id), request.batch_version, request.cursor)
        )

    def lookup_exact_v2(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2 | None:
        return self.objects.get((request.organization_id, request.object_kind, request.object_id))


def build_resolution_reader_v2(store: InMemoryResolutionReaderV2Store) -> ReadResolutionV2:
    return ReadResolutionV2(store)


__all__ = ["InMemoryResolutionReaderV2Store", "build_resolution_reader_v2"]
