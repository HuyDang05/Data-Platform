"""Read publication status for v7."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.domain.publication import Publication
from data_platform.shared.contracts.access import AccessContext


class GetPublication:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, publication_id: UUID, context: AccessContext) -> Publication:
        with self._repository.transaction() as unit:
            publication = unit.get_publication(context.tenant_id, publication_id)
        if publication is None:
            raise ResourceNotFoundError("Publication was not found")
        return publication

    def list_for_asset(
        self,
        asset_id: UUID,
        context: AccessContext,
        *,
        asset_version: int | None = None,
    ) -> tuple[Publication, ...]:
        with self._repository.transaction() as unit:
            if unit.get_asset(context.tenant_id, asset_id) is None:
                raise ResourceNotFoundError("Asset not found")
            return tuple(
                unit.list_publications_for_asset(
                    context.tenant_id, asset_id, asset_version=asset_version
                )
            )
