"""Cursor-bounded reader for the ordered pages sealed into an M02 collection."""

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
)
from data_platform.layer2_processing.m02_ingestion.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionPageV1,
)


class ReadRawCollectionPage:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, request: RawEnvelopeCollectionPageRequestV1) -> RawEnvelopeCollectionPageV1:
        try:
            start = int(request.cursor or "0")
        except ValueError as error:
            raise IngestionError("L2-M02-CURSOR-INVALID", "NON_RETRYABLE") from error
        if start < 0:
            raise IngestionError("L2-M02-CURSOR-INVALID", "NON_RETRYABLE")
        with self._uow_factory() as uow:
            root = uow.store.get_collection_by_artifact(
                request.organization_id, request.root_reference_id
            )
            if root is None or not root.visible or root.root_checksum != request.root_checksum:
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            session = uow.store.get_session(request.organization_id, root.session_id)
            binding = uow.store.get_binding(request.organization_id, root.session_id)
            all_pages = uow.store.list_batches(request.organization_id, root.session_id)
            if session is None or binding is None or len(all_pages) != root.page_count:
                raise IngestionError("L2-M02-COLLECTION-INCOMPLETE", "QUARANTINED")
            if tuple(page.sequence for page in all_pages) != tuple(range(1, root.page_count + 1)):
                raise IngestionError("L2-M02-COLLECTION-SEQUENCE-GAP", "QUARANTINED")
            selected = all_pages[start : start + request.max_pages]
            if start > len(all_pages):
                raise IngestionError("L2-M02-CURSOR-INVALID", "NON_RETRYABLE")
            references_list: list[RawEnvelopeBatchReferenceV1] = []
            for page in selected:
                page_checkpoint = uow.store.get_checkpoint_for_batch(
                    request.organization_id, page.batch_reference_id
                )
                if page_checkpoint is None:
                    raise IngestionError("L2-M02-COLLECTION-INCOMPLETE", "QUARANTINED")
                references_list.append(
                    RawEnvelopeBatchReferenceV1(
                        organization_id=request.organization_id,
                        run_id=session.run_id,
                        step_run_id=session.step_run_id,
                        source_id=binding.source_id,
                        config_version_id=binding.config_version_id,
                        manifest_id=binding.manifest_id,
                        manifest_version=binding.manifest_version,
                        reference_id=binding.reference_id,
                        asset_id=binding.asset_id,
                        batch_reference_id=page.batch_reference_id,
                        batch_sequence=page.sequence,
                        artifact=ImmutableArtifactReferenceV1(
                            artifact_id=page.batch_reference_id,
                            artifact_kind="RAW_ENVELOPE_BATCH",
                            artifact_version=1,
                            checksum_sha256=page.content_checksum,
                        ),
                        record_count=page.record_count,
                        canonical_size_bytes=page.canonical_bytes,
                        batch_checksum=page.content_checksum,
                        checkpoint_reference_id=page_checkpoint.checkpoint_reference_id,
                        source_observed_from=page.source_observed_from,
                        source_observed_to=page.source_observed_to,
                    )
                )
            references = tuple(references_list)
        next_offset = start + len(references)
        return RawEnvelopeCollectionPageV1(
            organization_id=request.organization_id,
            root_reference_id=root.root_reference_id,
            root_checksum=root.root_checksum,
            pages=references,
            next_cursor=str(next_offset) if next_offset < root.page_count else None,
        )


__all__ = ["ReadRawCollectionPage"]
