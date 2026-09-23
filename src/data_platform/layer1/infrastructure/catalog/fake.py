"""In-process catalog with FQN identity and ETag. No network."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from data_platform.layer1.application.ports.external_catalog import CatalogEntity
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_states import CatalogTrustState


class FakeCatalog:
    def __init__(self) -> None:
        self._entities: dict[tuple[str, str], CatalogEntity] = {}
        self.unavailable = False
        self.upsert_count = 0
        self.created_count = 0
        self._forced_error: Layer1V7ErrorCode | None = None
        self._forced_retryable = False
        self._ambiguous_before_write = False
        self._ambiguous_after_write = False

    def inject_unavailable(self, unavailable: bool = True) -> None:
        self.unavailable = unavailable

    def inject_503(self) -> None:
        self.inject_unavailable(True)

    def inject_error(self, code: Layer1V7ErrorCode, *, retryable: bool = False) -> None:
        self._forced_error = code
        self._forced_retryable = retryable

    def inject_write_ambiguous(self, *, after_write: bool = False) -> None:
        self._ambiguous_before_write = not after_write
        self._ambiguous_after_write = after_write

    def mutate_external(
        self,
        tenant_id: str,
        catalog_fqn: str,
        *,
        owner: str = "external-editor",
    ) -> CatalogEntity:
        existing = self._entities[(tenant_id, catalog_fqn)]
        body = dict(existing.body)
        body["owner"] = owner
        bumped = str(int(existing.external_version) + 1)
        updated = replace(
            existing,
            body=body,
            external_version=bumped,
            etag=f'W/"{bumped}-ext"',
        )
        self._entities[(tenant_id, catalog_fqn)] = updated
        return updated

    def entity_count(self) -> int:
        return len(self._entities)

    def get_by_fqn(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity | None:
        if self.unavailable:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_UNAVAILABLE,
                "Catalog is temporarily unavailable",
                retryable=True,
            )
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
        if self._ambiguous_before_write:
            self._ambiguous_before_write = False
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_WRITE_AMBIGUOUS,
                "Catalog write result is unknown",
                retryable=True,
            )
        self.upsert_count += 1
        key = (tenant_id, catalog_fqn)
        existing = self._entities.get(key)
        if existing is not None and etag is None:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_WRITE_AMBIGUOUS,
                "Catalog entity already exists; GET by FQN before retry create",
                retryable=True,
            )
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
        if self._ambiguous_after_write:
            self._ambiguous_after_write = False
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_WRITE_AMBIGUOUS,
                "Catalog write result is unknown",
                retryable=True,
            )
        return entity

    def mark_deprecated(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity:
        key = (tenant_id, catalog_fqn)
        existing = self._entities.get(key)
        if existing is None:
            raise PublicationContractError(
                Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                "Catalog entity was not found",
            )
        body = dict(existing.body)
        body["trust_state"] = CatalogTrustState.DEPRECATED.value
        body["lifecycle"] = "DEPRECATED"
        bumped = str(int(existing.external_version) + 1)
        updated = replace(
            existing,
            body=body,
            external_version=bumped,
            etag=f'W/"{bumped}"',
        )
        self._entities[key] = updated
        return updated

    def evict(self, tenant_id: str, catalog_fqn: str) -> None:
        """Drop the external entity only. Layer 1 records stay."""
        self._entities.pop((tenant_id, catalog_fqn), None)
