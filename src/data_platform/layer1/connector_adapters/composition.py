"""Module-local deterministic composition; intentionally not globally activated."""

from collections.abc import Iterable

from .application.catalog import ConnectorCatalogService
from .application.descriptor_reader import CatalogDescriptorReader
from .domain.catalog import canonical_connector_catalog
from .domain.descriptors import AdapterBinding
from .domain.registry import AdapterCatalog


def build_descriptor_reader(bindings: Iterable[AdapterBinding]) -> CatalogDescriptorReader:
    return CatalogDescriptorReader(AdapterCatalog(bindings))


def build_connector_catalog_service() -> ConnectorCatalogService:
    """Build the module-local catalog facade without activating a provider."""
    return ConnectorCatalogService(canonical_connector_catalog())
