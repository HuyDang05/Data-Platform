"""M06 adapters that depend only on public M04/M05 contracts."""

from collections.abc import Callable
from hashlib import sha256
from typing import Any

from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
    NormalizationBatchResolveRequestV1,
)
from data_platform.layer2.cleaning_normalization.public.v2 import (
    NormalizationBatchPageV2,
    NormalizationBatchReaderV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceResolverV2,
    NormalizationBatchReferenceV2,
    NormalizationBatchResolveRequestV2,
    OutputKindCountV2,
)
from data_platform.layer2.contracts.v1.references import ImmutableArtifactReferenceV1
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
from data_platform.layer2.processing_workflow.public.v2.references import ExactRefV1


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


class NormalizationV1Bridge:
    """Exact V2 view over the published M04 V1 batch reader.

    M04 seals V1 batches; their identity (batch id, root checksum) and pages
    are unchanged, only re-expressed in the V2 envelope M06 consumes.
    """

    def __init__(
        self,
        resolve_v1: Callable[[NormalizationBatchResolveRequestV1], Any],
        read_v1: Callable[[NormalizationBatchReadRequestV1], Any],
    ) -> None:
        self._resolve_v1, self._read_v1 = resolve_v1, read_v1

    def resolve(self, request: NormalizationBatchResolveRequestV2) -> NormalizationBatchReferenceV2:
        if request.batch_version != 1:
            raise ValueError("normalization batch version mismatch")
        value = self._resolve_v1(
            NormalizationBatchResolveRequestV1(
                organization_id=request.organization_id,
                artifact=ImmutableArtifactReferenceV1(
                    artifact_id=request.batch_id,
                    artifact_kind="NORMALIZATION_BATCH",
                    artifact_version=1,
                    checksum_sha256=request.root_checksum,
                ),
            )
        )
        if (
            value.organization_id != request.organization_id
            or value.root_checksum != request.root_checksum
            or value.batch_id != request.batch_id
        ):
            raise ValueError("normalization batch binding mismatch")
        return NormalizationBatchReferenceV2(
            organization_id=value.organization_id,
            batch_id=value.batch_id,
            batch_version=1,
            output_count=value.output_count,
            counts=(OutputKindCountV2(output_kind=value.output_kind, count=value.output_count),),
            root_checksum=value.root_checksum,
            terminal_checkpoint=ExactRefV1(
                owner="L2-M04",
                kind="TERMINAL_CHECKPOINT",
                organization_id=value.organization_id,
                object_id=str(value.terminal_checkpoint_id),
                version=1,
                schema_name="data-platform.l2.m04.terminal-checkpoint",
                schema_version="1.0",
                checksum=sha256(
                    f"{value.terminal_checkpoint_id}:{value.root_checksum}".encode()
                ).hexdigest(),
            ),
        )

    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2:
        if request.batch_version != 1:
            raise ValueError("normalization batch version mismatch")
        value = self._read_v1(
            NormalizationBatchReadRequestV1(
                organization_id=request.organization_id,
                consumer_module="L2-M06",
                batch_id=request.batch_id,
                root_checksum=request.root_checksum,
                cursor=request.cursor,
                page_size=request.page_size,
            )
        )
        if value.root_checksum != request.root_checksum:
            raise ValueError("normalization page binding mismatch")
        cursor = request.cursor or ""
        page_number = int(cursor) // request.page_size + 1 if cursor.isdigit() else 1
        return NormalizationBatchPageV2(
            organization_id=value.organization_id,
            batch_id=value.batch_id,
            batch_version=1,
            root_checksum=value.root_checksum,
            page_number=max(page_number, 1),
            outputs=value.outputs,
            next_cursor=value.next_cursor,
            page_checksum=value.page_checksum,
        )


__all__ = ["EntityPublicAdapter", "NormalizationPublicAdapter", "NormalizationV1Bridge"]
