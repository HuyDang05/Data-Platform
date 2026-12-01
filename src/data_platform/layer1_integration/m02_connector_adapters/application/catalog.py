"""Queries and policy facade over the canonical connector catalog."""

from __future__ import annotations

from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import (
    CapabilityDecision,
    ConnectorAction,
    ConnectorDefinition,
    ConnectorDefinitionCatalog,
    DataKind,
)


class ConnectorCatalogService:
    def __init__(self, catalog: ConnectorDefinitionCatalog) -> None:
        self._catalog = catalog

    def list_definitions(self) -> tuple[ConnectorDefinition, ...]:
        return self._catalog.list()

    def get_definition(self, connector_key: str) -> ConnectorDefinition | None:
        return self._catalog.get(connector_key)

    def evaluate_action(
        self,
        connector_key: str,
        action: ConnectorAction,
        *,
        compatible_binding: bool,
        requested_data_kind: DataKind | None,
    ) -> CapabilityDecision:
        return self._catalog.evaluate(
            connector_key,
            action,
            compatible_binding=compatible_binding,
            requested_data_kind=requested_data_kind,
        )
