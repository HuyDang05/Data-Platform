"""Select one exact enabled descriptor before a new configuration is built."""

from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterDescriptor,
    SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.registry import AdapterCatalog


def select_adapter(
    catalog: AdapterCatalog, source_type: SourceType, required_major: int
) -> AdapterDescriptor:
    descriptor = catalog.select_for_new_config(source_type, required_major)
    if descriptor is None:
        raise LookupError("no enabled adapter matches the requested family")
    return descriptor
