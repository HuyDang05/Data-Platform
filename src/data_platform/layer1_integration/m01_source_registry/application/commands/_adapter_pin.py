"""M01-owned pin orchestration against its descriptor consumer port."""

from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    AdapterDescriptorStatus,
)
from data_platform.layer1_integration.m01_source_registry.domain.configuration import AdapterPin
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceType
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.policies import (
    baseline_adapter_major,
)


def pin_for_new_config(
    adapters: AdapterDescriptorReader,
    source_type: SourceType,
    requested: AdapterPin | None,
) -> AdapterPin:
    if requested is None:
        descriptor = adapters.select_for_new_config(
            source_type, baseline_adapter_major(source_type)
        )
    else:
        descriptor = adapters.get_exact(source_type, requested)
    if descriptor is None:
        raise SourceRegistryError(
            "L1-ADAPTER-NOT-FOUND",
            "an exact enabled adapter is required before creating a DRAFT",
            status=422,
        )
    if descriptor.status is not AdapterDescriptorStatus.ENABLED:
        raise SourceRegistryError(
            "L1-ADAPTER-NOT-ENABLED",
            "the selected adapter is not enabled for new configurations",
            status=422,
        )
    selected = AdapterPin(descriptor.key, descriptor.version, descriptor.checksum)
    if requested is not None and selected != requested:
        raise SourceRegistryError(
            "L1-ADAPTER-PIN-MISMATCH", "the adapter descriptor does not match the requested pin"
        )
    return selected
