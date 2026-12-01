"""Resolve exact pinned adapters without latest-version fallback."""

from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterPin,
    AdapterStatus,
    SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.registry import AdapterCatalog


def resolve_adapter(
    catalog: AdapterCatalog,
    source_type: SourceType,
    pin: AdapterPin,
    *,
    allow_deprecated: bool = True,
) -> AdapterBinding:
    binding = catalog.resolve_exact(source_type, pin)
    if binding is None:
        raise LookupError("exact adapter pin is not registered")
    if binding.descriptor.status is AdapterStatus.DISABLED:
        raise LookupError("exact adapter is disabled")
    if binding.descriptor.status is AdapterStatus.DEPRECATED and not allow_deprecated:
        raise LookupError("exact adapter is deprecated")
    return binding
