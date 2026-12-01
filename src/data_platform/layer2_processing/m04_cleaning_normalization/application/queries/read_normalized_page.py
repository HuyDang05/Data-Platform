"""Authorized terminal-only normalized batch retrieval."""

from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
)

from ..authorization import require_organization


class ReadNormalizedPage:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, request: NormalizationBatchReadRequestV1) -> NormalizationBatchPageV1:
        with self._uow_factory() as uow:
            page = uow.store.read_page(request)
        if page is None:
            raise NormalizationError("L2-M04-NOT-FOUND")
        require_organization(request.organization_id, page.organization_id)
        if page.root_checksum != request.root_checksum:
            raise NormalizationError("L2-M04-NOT-FOUND")
        return page


__all__ = ["ReadNormalizedPage"]
