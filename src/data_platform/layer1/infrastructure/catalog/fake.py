"""In-process catalog with FQN identity and ETag. No network."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.application.ports.external_catalog import CatalogEntity
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError


class FakeCatalog:
    def __init__(self) -> None:
        self._entities: dict[tuple[str, str], CatalogEntity] = {}
        self.unavailable = False

    def inject_unavailable(self, unavailable: bool = True) -> None:
        self.unavailable = unavailable

    def get_by_fqn(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity | None:
        return self._entities.get((tenant_id, catalog_fqn))

    def upsert(
        self,
        *,
        tenant_id: str,
        catalog_fqn: str,
        catalog_kind: str,
        body: dict[str, object],
        etag: str | None,
    ) -> CatalogEntity:
        if self.unavailable:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_UNAVAILABLE,
                "Catalog is temporarily unavailable",
                retryable=True,
            )
        key = (tenant_id, catalog_fqn)
        existing = self._entities.get(key)
        if existing is not None and etag is not None and existing.etag != etag:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT,
                "Catalog entity was modified externally",
            )
        version = "1" if existing is None else str(int(existing.external_version) + 1)
        entity = CatalogEntity(
            external_id=existing.external_id if existing is not None else str(uuid4()),
            catalog_fqn=catalog_fqn,
            catalog_kind=catalog_kind,
            external_version=version,
            etag=f'W/"{version}"',
            body=dict(body),
        )
        self._entities[key] = entity
        return entity
