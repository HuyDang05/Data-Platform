"""Module-local deterministic composition; intentionally not globally activated."""

from collections.abc import Iterable
from dataclasses import replace

from .application.catalog import ConnectorCatalogService
from .application.descriptor_reader import CatalogDescriptorReader
from .domain.catalog import (
    ConnectorAction,
    ConnectorDefinitionCatalog,
    RuntimeStatus,
    canonical_connector_catalog,
)
from .domain.descriptors import AdapterBinding
from .domain.registry import AdapterCatalog


def build_descriptor_reader(bindings: Iterable[AdapterBinding]) -> CatalogDescriptorReader:
    return CatalogDescriptorReader(AdapterCatalog(bindings))


def build_connector_catalog_service(
    available_connectors: frozenset[str] = frozenset(),
) -> ConnectorCatalogService:
    """Build the catalog, optionally exposing explicitly activated development runtimes."""
    catalog = canonical_connector_catalog()
    if not available_connectors:
        return ConnectorCatalogService(catalog)
    definitions = []
    for definition in catalog.list():
        if definition.key not in available_connectors:
            definitions.append(definition)
            continue
        definitions.append(
            replace(
                definition,
                runtime_status=RuntimeStatus.AVAILABLE,
                adapter_available=True,
                allowed_actions=frozenset(
                    {
                        ConnectorAction.VIEW,
                        ConnectorAction.CREATE_SOURCE,
                        ConnectorAction.VALIDATE,
                        ConnectorAction.DISCOVER,
                    }
                ),
                disabled_reason=None,
            )
        )
    return ConnectorCatalogService(ConnectorDefinitionCatalog(tuple(definitions)))
