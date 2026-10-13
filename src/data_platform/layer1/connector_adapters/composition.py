"""Module-local deterministic composition; intentionally not globally activated."""

from collections.abc import Iterable

from .application.descriptor_reader import CatalogDescriptorReader
from .domain.descriptors import AdapterBinding
from .domain.registry import AdapterCatalog


def build_descriptor_reader(bindings: Iterable[AdapterBinding]) -> CatalogDescriptorReader:
    return CatalogDescriptorReader(AdapterCatalog(bindings))
