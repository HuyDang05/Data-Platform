"""Public L1-M02 business application surface."""

from .assess_compatibility import assess_adapter_compatibility
from .catalog import ConnectorCatalogService
from .descriptor_reader import CatalogDescriptorReader
from .open_reader import close_reader, open_reader
from .resolve_adapter import resolve_adapter
from .runtime_registry import (
    ConnectorRuntimeBinding,
    ConnectorRuntimeRegistry,
    ConnectorRuntimeUnavailable,
)
from .select_adapter import select_adapter

__all__ = [
    "CatalogDescriptorReader",
    "ConnectorCatalogService",
    "ConnectorRuntimeBinding",
    "ConnectorRuntimeRegistry",
    "ConnectorRuntimeUnavailable",
    "assess_adapter_compatibility",
    "close_reader",
    "open_reader",
    "resolve_adapter",
    "select_adapter",
]
