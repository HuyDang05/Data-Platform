"""Mark catalog entity DEPRECATED after missing-run threshold. Never hard-delete."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.external_catalog import CatalogEntity, ExternalCatalog
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication import Publication
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.shared.contracts.access import AccessContext


class _DeprecationPolicy(Protocol):
    missing_runs_before_deprecate: int


@dataclass(frozen=True, slots=True)
class DeprecateCatalogEntityResult:
    deprecated: bool
    entity: CatalogEntity | None
    publications: tuple[Publication, ...]


class DeprecateCatalogEntity:
    def __init__(
        self,
        repository: CatalogRepository,
        catalog: ExternalCatalog,
        policy: _DeprecationPolicy,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._policy = policy

    def execute(
        self,
        asset_id: UUID,
        *,
        missing_runs: int,
        context: AccessContext,
    ) -> DeprecateCatalogEntityResult:
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Asset was not found",
                )
            publications = tuple(
                unit.list_publications_for_asset(context.tenant_id, asset_id)
            )
            catalog_fqn = next(
                (
                    item.catalog_ref
                    for item in publications
                    if item.status is PublicationStatus.SUCCEEDED and item.catalog_ref
                ),
                None,
            )
            if catalog_fqn is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "No catalog entity is linked to this asset",
                )
            if missing_runs < self._policy.missing_runs_before_deprecate:
                return DeprecateCatalogEntityResult(
                    False,
                    self._catalog.get_by_fqn(context.tenant_id, catalog_fqn),
                    publications,
                )
            entity = self._catalog.mark_deprecated(context.tenant_id, catalog_fqn)
            return DeprecateCatalogEntityResult(True, entity, publications)
