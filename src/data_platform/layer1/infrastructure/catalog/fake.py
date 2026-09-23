"""In-process catalog with FQN identity and ETag. No network."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.application.ports.external_catalog import CatalogEntity
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError


class FakeCatalog:
    def __init__(self) -> None:
        self._entities: dict[tuple[str, str], CatalogEntity] = {}
        self.unavailable = False
        self.upsert_count = 0
        self.created_count = 0
        self._forced_error: Layer1V7ErrorCode | None = None
        self._forced_retryable = False

    def inject_unavailable(self, unavailable: bool = True) -> None:
        self.unavailable = unavailable

    def inject_503(self) -> None:
        self.inject_unavailable(True)

    def inject_error(self, code: Layer1V7ErrorCode, *, retryable: bool = False) -> None:
        self._forced_error = code
        self._forced_retryable = retryable

    def entity_count(self) -> int:
        return len(self._entities)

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
        if self._forced_error is not None:
            raise PublicationContractError(
                self._forced_error,
                "Catalog adapter rejected the write",
                retryable=self._forced_retryable,
            )
        self.upsert_count += 1
        key = (tenant_id, catalog_fqn)
        existing = self._entities.get(key)
        if existing is not None and etag is not None and existing.etag != etag:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT,
                "Catalog entity was modified externally",
            )
        if existing is None:
            self.created_count += 1
            version = "1"
            external_id = str(uuid4())
        else:
            version = str(int(existing.external_version) + 1)
            external_id = existing.external_id
        entity = CatalogEntity(
            external_id=external_id,
            catalog_fqn=catalog_fqn,
            catalog_kind=catalog_kind,
            external_version=version,
            etag=f'W/"{version}"',
            body=dict(body),
        )
        self._entities[key] = entity
        return entity
