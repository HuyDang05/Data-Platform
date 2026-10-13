"""Framework-free L1-M02 domain."""

from .descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterPin,
    AdapterStatus,
    SourceType,
)
from .registry import AdapterCatalog

__all__ = [
    "AdapterBinding",
    "AdapterCapability",
    "AdapterCatalog",
    "AdapterDescriptor",
    "AdapterPin",
    "AdapterStatus",
    "SourceType",
]
