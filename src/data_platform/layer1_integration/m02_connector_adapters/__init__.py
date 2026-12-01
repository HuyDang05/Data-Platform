"""L1-M02 connector adapter business logic."""

from .application import CatalogDescriptorReader, ConnectorRuntimeRegistry
from .composition import build_descriptor_reader
from .contracts import *  # noqa: F403
from .contracts import __all__ as _contract_exports

__all__ = [
    "CatalogDescriptorReader",
    "ConnectorRuntimeRegistry",
    "build_descriptor_reader",
    *_contract_exports,
]
