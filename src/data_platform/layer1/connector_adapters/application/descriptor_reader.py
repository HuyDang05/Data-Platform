"""M02 facade satisfying the M01-owned descriptor-reader protocol."""

from data_platform.layer1.connector_adapters.domain.descriptors import AdapterPin, SourceType
from data_platform.layer1.connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1.source_registry.application.ports.facts import (
    AdapterDescriptorFact,
    AdapterDescriptorStatus,
)
from data_platform.layer1.source_registry.domain.configuration import AdapterPin as M01AdapterPin
from data_platform.layer1.source_registry.domain.enums import SourceType as M01SourceType


class CatalogDescriptorReader:
    def __init__(self, catalog: AdapterCatalog) -> None:
        self._catalog = catalog

    def select_for_new_config(
        self, source_type: M01SourceType, required_major: int
    ) -> AdapterDescriptorFact | None:
        descriptor = self._catalog.select_for_new_config(
            SourceType(source_type.value), required_major
        )
        return _fact(descriptor) if descriptor else None

    def get_exact(
        self, source_type: M01SourceType, adapter_pin: M01AdapterPin
    ) -> AdapterDescriptorFact | None:
        binding = self._catalog.resolve_exact(
            SourceType(source_type.value),
            AdapterPin(adapter_pin.key, adapter_pin.version, adapter_pin.checksum),
        )
        return _fact(binding.descriptor) if binding else None


def _fact(descriptor: object) -> AdapterDescriptorFact:
    from data_platform.layer1.connector_adapters.domain.descriptors import AdapterDescriptor

    if not isinstance(descriptor, AdapterDescriptor):
        raise TypeError("descriptor expected")
    return AdapterDescriptorFact(
        source_type=M01SourceType(descriptor.source_type.value),
        key=descriptor.key,
        version=descriptor.version,
        checksum=descriptor.checksum,
        status=AdapterDescriptorStatus(descriptor.status.value),
        capabilities=frozenset(capability.value for capability in descriptor.capabilities),
    )
