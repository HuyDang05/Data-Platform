"""Gateway queries over versioned public module contracts."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, NoReturn, Protocol, cast

from data_platform.layer1.connector_adapters.application.catalog import ConnectorCatalogService

from .domain import sanitize_projection


class GatewayUnavailable(RuntimeError):
    def __init__(self, code: str, detail: str, status_code: int = 503) -> None:
        super().__init__(detail)
        self.code, self.detail, self.status_code = code, detail, status_code


class SourceReader(Protocol):
    def list_sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]: ...


class GatewayService:
    def __init__(
        self, catalog: ConnectorCatalogService, source_reader: SourceReader | None = None
    ) -> None:
        self._catalog = catalog
        self._source_reader = source_reader

    def dashboard(self) -> dict[str, Any]:
        definitions = self._catalog.list_definitions()
        return {
            "connector_count": len(definitions),
            "available_connector_count": sum(
                item.runtime_status.value == "AVAILABLE" for item in definitions
            ),
            "source_summary": {"status": "UNAVAILABLE"},
            "run_summary": {"status": "UNAVAILABLE"},
        }

    def connectors(self) -> list[dict[str, Any]]:
        return [sanitize_projection(asdict(item)) for item in self._catalog.list_definitions()]

    def connector(self, connector_key: str) -> dict[str, Any]:
        definition = self._catalog.get_definition(connector_key)
        if definition is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "connector was not found", 404)
        return cast(dict[str, Any], sanitize_projection(asdict(definition)))

    def sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        reader = self._source_reader
        if reader is None:
            self.unavailable("sources")
        items, cursor = reader.list_sources(organization_id, principal_id, roles, page_size)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], cursor

    @staticmethod
    def unavailable(capability: str) -> NoReturn:
        raise GatewayUnavailable(
            "MANAGEMENT_DEPENDENCY_UNAVAILABLE",
            f"{capability} is not composed for the current runtime profile",
        )
