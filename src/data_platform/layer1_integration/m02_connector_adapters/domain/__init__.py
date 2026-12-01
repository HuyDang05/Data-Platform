"""Framework-free L1-M02 domain."""

from .catalog import (
    CATALOG_KEYS,
    CapabilityDecision,
    ConnectorAction,
    ConnectorDefinition,
    ConnectorDefinitionCatalog,
    DataKind,
    NativeCategory,
    ProjectScope,
    RuntimeStatus,
    canonical_connector_catalog,
)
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
    "CATALOG_KEYS",
    "AdapterBinding",
    "AdapterCapability",
    "AdapterCatalog",
    "AdapterDescriptor",
    "AdapterPin",
    "AdapterStatus",
    "CapabilityDecision",
    "ConnectorAction",
    "ConnectorDefinition",
    "ConnectorDefinitionCatalog",
    "DataKind",
    "NativeCategory",
    "ProjectScope",
    "RuntimeStatus",
    "SourceType",
    "canonical_connector_catalog",
]
