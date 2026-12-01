"""Resolve a generic M01 artifact to an exact terminal M04 public reference."""

from collections.abc import Sequence
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ImmutableArtifactReferenceV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
)


def _matches(
    artifact: ImmutableArtifactReferenceV1, reference: NormalizationBatchReferenceV1
) -> bool:
    return (
        artifact.artifact_kind == "NORMALIZATION_BATCH"
        and artifact.artifact_version == 1
        and artifact.checksum_sha256 == reference.root_checksum
    )


class ResolveNormalizationBatchReference:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self, request: NormalizationBatchResolveRequestV1
    ) -> NormalizationBatchReferenceV1:
        with self._uow_factory() as uow:
            reference = uow.store.get_batch(request.organization_id, request.artifact.artifact_id)
            if reference is None or not _matches(request.artifact, reference):
                raise ValueError("L2-M04-NOT-FOUND")
            return reference

    def resolve_many(
        self, organization_id: str, artifacts: Sequence[ImmutableArtifactReferenceV1]
    ) -> dict[UUID, NormalizationBatchReferenceV1]:
        """Same checks as ``__call__`` in one transaction; unresolved artifacts are omitted."""
        wanted = {
            item.artifact_id: item
            for item in artifacts
            if item.artifact_kind == "NORMALIZATION_BATCH"
        }
        if not wanted:
            return {}
        with self._uow_factory() as uow:
            found = uow.store.get_batches(organization_id, tuple(wanted))
        return {
            artifact_id: reference
            for artifact_id, reference in found.items()
            if _matches(wanted[artifact_id], reference)
        }


__all__ = ["ResolveNormalizationBatchReference"]
