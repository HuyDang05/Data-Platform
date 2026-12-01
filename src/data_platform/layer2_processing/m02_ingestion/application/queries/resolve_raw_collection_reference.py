"""Resolve a generic sealed collection artifact to the M02 public contract."""

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
)
from data_platform.layer2_processing.m02_ingestion.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeCollectionReferenceV1,
    RawEnvelopeCollectionResolveRequestV1,
)


class ResolveRawCollectionReference:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self, request: RawEnvelopeCollectionResolveRequestV1
    ) -> RawEnvelopeCollectionReferenceV1:
        with self._uow_factory() as uow:
            root = uow.store.get_collection_by_artifact(
                request.organization_id, request.artifact.artifact_id
            )
            if root is None or not root.visible:
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            session = uow.store.get_session(request.organization_id, root.session_id)
            binding = uow.store.get_binding(request.organization_id, root.session_id)
            if (
                session is None
                or binding is None
                or (
                    request.artifact.artifact_kind != "RAW_ENVELOPE_COLLECTION"
                    or request.artifact.artifact_version != 1
                    or request.artifact.checksum_sha256 != root.root_checksum
                )
            ):
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            return RawEnvelopeCollectionReferenceV1(
                organization_id=request.organization_id,
                run_id=session.run_id,
                step_run_id=session.step_run_id,
                source_id=binding.source_id,
                config_version_id=binding.config_version_id,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                reference_id=binding.reference_id,
                asset_id=binding.asset_id,
                session_id=root.session_id,
                root_reference_id=root.root_reference_id,
                artifact=ImmutableArtifactReferenceV1(
                    artifact_id=root.root_reference_id,
                    artifact_kind="RAW_ENVELOPE_COLLECTION",
                    artifact_version=1,
                    checksum_sha256=root.root_checksum,
                ),
                page_count=root.page_count,
                total_record_count=root.total_record_count,
                total_canonical_size_bytes=root.total_canonical_size_bytes,
                first_page_sequence=root.first_page_sequence,
                last_page_sequence=root.last_page_sequence,
                source_observed_from=root.source_observed_from,
                source_observed_to=root.source_observed_to,
                terminal_checkpoint_reference_id=root.terminal_checkpoint_reference_id,
                ordered_page_root_checksum=root.root_checksum,
            )


__all__ = ["ResolveRawCollectionReference"]
