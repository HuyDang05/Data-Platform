"""External catalog projection port. Fake is the P1 default."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CatalogEntity:
    external_id: str
    catalog_fqn: str
    catalog_kind: str
    external_version: str
    etag: str
    body: dict[str, object]


class ExternalCatalog(Protocol):
    def get_by_fqn(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity | None: ...

    def upsert(
        self,
        *,
        tenant_id: str,
        catalog_fqn: str,
        catalog_kind: str,
        body: dict[str, object],
        etag: str | None,
    ) -> CatalogEntity: ...

    def mark_deprecated(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity: ...
