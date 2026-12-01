"""Reviewed L1-M02 contract models."""

from .catalog import (
    AcceptedDataKind,
    AllowedAction,
    AssetEligibility,
    ConnectorCapabilityDecisionV1,
    ConnectorCatalogV1,
    ConnectorDefinitionV1,
    ProjectScope,
    RuntimeStatus,
)
from .common import AdapterPinV1, SourceType
from .compatibility import (
    AdapterCompatibilityReportV1,
    CompatibilityDecision,
    CompatibilityDimensionName,
    CompatibilityDimensionV1,
)
from .descriptors import (
    AdapterCapability,
    AdapterDescriptorRequestV1,
    AdapterDescriptorV1,
    AdapterStatus,
    DescriptorOperation,
)
from .discovery import (
    ProviderCursorV1,
    TechnicalAttributesV1,
    TechnicalDiscoveryPageV1,
    TechnicalDiscoveryV1,
    TechnicalItemKind,
    TechnicalItemV1,
)
from .errors import ErrorCategory, NormalizedAdapterErrorV1
from .operations import ConnectorOperationV1, PostgreSQLEndpointV1
from .reader import (
    CloseReaderV1,
    OpenReaderV1,
    ReaderCapability,
    ReaderHandleV1,
    ReaderPageV1,
    ReferenceBindingV1,
    ReferenceStatus,
)
from .validation import (
    Availability,
    TechnicalValidationV1,
    ValidationFactV1,
    ValidationOperation,
    ValidationOutcome,
)

__all__ = [
    "AcceptedDataKind",
    "AdapterCapability",
    "AdapterCompatibilityReportV1",
    "AdapterDescriptorRequestV1",
    "AdapterDescriptorV1",
    "AdapterPinV1",
    "AdapterStatus",
    "AllowedAction",
    "AssetEligibility",
    "Availability",
    "CloseReaderV1",
    "CompatibilityDecision",
    "CompatibilityDimensionName",
    "CompatibilityDimensionV1",
    "ConnectorCapabilityDecisionV1",
    "ConnectorCatalogV1",
    "ConnectorDefinitionV1",
    "ConnectorOperationV1",
    "DescriptorOperation",
    "ErrorCategory",
    "NormalizedAdapterErrorV1",
    "OpenReaderV1",
    "PostgreSQLEndpointV1",
    "ProjectScope",
    "ProviderCursorV1",
    "ReaderCapability",
    "ReaderHandleV1",
    "ReaderPageV1",
    "ReferenceBindingV1",
    "ReferenceStatus",
    "RuntimeStatus",
    "SourceType",
    "TechnicalAttributesV1",
    "TechnicalDiscoveryPageV1",
    "TechnicalDiscoveryV1",
    "TechnicalItemKind",
    "TechnicalItemV1",
    "TechnicalValidationV1",
    "ValidationFactV1",
    "ValidationOperation",
    "ValidationOutcome",
]
