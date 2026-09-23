"""Optional OpenMetadata REST adapter. Disabled by default. No SDK and no HTTP."""

from __future__ import annotations

from data_platform.layer1.application.ports.external_catalog import CatalogEntity
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError


class OpenMetadataRestCatalog:
    """Stub REST catalog. Runtime bootstrap keeps FakeCatalog as the default."""

    def __init__(self, *, enabled: bool = False, base_url: str | None = None) -> None:
        self.enabled = enabled
        self.base_url = base_url
        self.http_call_count = 0

    def _reject(self) -> None:
        if not self.enabled:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_UNAVAILABLE,
                "OpenMetadata REST adapter is not enabled",
            )
        raise PublicationContractError(
            Layer1V7ErrorCode.CATALOG_UNAVAILABLE,
            "OpenMetadata REST adapter is a stub and does not perform HTTP",
        )

    def get_by_fqn(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity | None:
        del tenant_id, catalog_fqn
        self._reject()
        return None

    def upsert(
        self,
        *,
        tenant_id: str,
        catalog_fqn: str,
        catalog_kind: str,
        body: dict[str, object],
        etag: str | None,
    ) -> CatalogEntity:
        del tenant_id, catalog_fqn, catalog_kind, body, etag
        self._reject()
        raise AssertionError("unreachable")

    def mark_deprecated(self, tenant_id: str, catalog_fqn: str) -> CatalogEntity:
        del tenant_id, catalog_fqn
        self._reject()
        raise AssertionError("unreachable")
