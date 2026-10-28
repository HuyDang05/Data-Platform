"""Resolve a generic M01 artifact to an exact terminal M04 public reference."""

from data_platform.layer2.cleaning_normalization.ports import UnitOfWorkFactory
from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
)


class ResolveNormalizationBatchReference:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self, request: NormalizationBatchResolveRequestV1
    ) -> NormalizationBatchReferenceV1:
        with self._uow_factory() as uow:
            reference = uow.store.get_batch(request.organization_id, request.artifact.artifact_id)
            if (
                reference is None
                or request.artifact.artifact_kind != "NORMALIZATION_BATCH"
                or request.artifact.artifact_version != 1
                or request.artifact.checksum_sha256 != reference.root_checksum
            ):
                raise ValueError("L2-M04-NOT-FOUND")
            return reference


__all__ = ["ResolveNormalizationBatchReference"]
