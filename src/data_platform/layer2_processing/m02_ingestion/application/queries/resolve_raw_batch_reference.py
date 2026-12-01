"""Resolve a generic M01 artifact to the exact committed M02 public reference."""

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
)
from data_platform.layer2_processing.m02_ingestion.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeBatchResolveRequestV1,
)


class ResolveRawBatchReference:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, request: RawEnvelopeBatchResolveRequestV1) -> RawEnvelopeBatchReferenceV1:
        with self._uow_factory() as uow:
            receipt = uow.store.get_batch_by_artifact(
                request.organization_id, request.artifact.artifact_id
            )
            if receipt is None or not receipt.visible:
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            binding = uow.store.get_binding(request.organization_id, receipt.session_id)
            checkpoint = uow.store.get_checkpoint(request.organization_id, receipt.session_id)
            session = uow.store.get_session(request.organization_id, receipt.session_id)
            session_pages = uow.store.list_batches(request.organization_id, receipt.session_id)
            if binding is None or checkpoint is None or session is None:
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            if not checkpoint.is_terminal or len(session_pages) != 1:
                raise IngestionError("L2-M02-COLLECTION-REPLAY-REQUIRED", "NON_RETRYABLE")
            if (
                request.artifact.artifact_kind != "RAW_ENVELOPE_BATCH"
                or request.artifact.artifact_version != 1
                or request.artifact.checksum_sha256 != receipt.content_checksum
            ):
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            return RawEnvelopeBatchReferenceV1(
                organization_id=request.organization_id,
                run_id=session.run_id,
                step_run_id=session.step_run_id,
                source_id=binding.source_id,
                config_version_id=binding.config_version_id,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                reference_id=binding.reference_id,
                asset_id=binding.asset_id,
                batch_reference_id=receipt.batch_reference_id,
                batch_sequence=receipt.sequence,
                artifact=ImmutableArtifactReferenceV1(
                    artifact_id=receipt.batch_reference_id,
                    artifact_kind="RAW_ENVELOPE_BATCH",
                    artifact_version=1,
                    checksum_sha256=receipt.content_checksum,
                ),
                record_count=receipt.record_count,
                canonical_size_bytes=receipt.canonical_bytes,
                batch_checksum=receipt.content_checksum,
                checkpoint_reference_id=checkpoint.checkpoint_reference_id,
                source_observed_from=receipt.source_observed_from,
                source_observed_to=receipt.source_observed_to,
            )


__all__ = ["ResolveRawBatchReference"]
