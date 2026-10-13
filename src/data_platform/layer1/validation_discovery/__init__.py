"""L1-M03 connection validation and source discovery module.

The package is available for module-local composition. Global Layer 1 activation remains disabled
until L1-CP03 is explicitly approved.
"""

from .contracts.v1 import (
    ConnectorReadReferenceV1,
    DiscoveryResultV1,
    ObservedHealthV1,
    SourceManifestV1,
    TechnicalDiscoveryPageV1,
    ValidationResultV1,
)

PUBLIC_MODULE = "L1-M03"

__all__ = [
    "PUBLIC_MODULE",
    "ConnectorReadReferenceV1",
    "DiscoveryResultV1",
    "ObservedHealthV1",
    "SourceManifestV1",
    "TechnicalDiscoveryPageV1",
    "ValidationResultV1",
]
