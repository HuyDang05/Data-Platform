"""M02 facade satisfying the M01-owned descriptor-reader protocol."""

from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorFact,
    AdapterDescriptorStatus,
    ConnectorActionDecisionFact,
)
from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    AdapterPin as M01AdapterPin,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    SourceType as M01SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import (
    LEGACY_SOURCE_TYPE_TO_CONNECTOR,
    ConnectorAction,
    ConnectorDefinitionCatalog,
    DataKind,
    canonical_connector_catalog,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterPin,
    SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.registry import AdapterCatalog


class CatalogDescriptorReader:
    def __init__(
        self,
        catalog: AdapterCatalog,
        definitions: ConnectorDefinitionCatalog | None = None,
    ) -> None:
        self._catalog = catalog
        self._definitions = definitions or canonical_connector_catalog()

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

    def evaluate_connector_action(
        self, source_type: M01SourceType, action: str
    ) -> ConnectorActionDecisionFact:
        connector_key = LEGACY_SOURCE_TYPE_TO_CONNECTOR[source_type.value]
        if connector_key is None:
            return ConnectorActionDecisionFact(
                None,
                action,
                False,
                "L1-CONNECTOR-LEGACY-ONLY",
                "legacy source type has no current catalog connector",
                frozenset(),
            )
        data_kind = {
            M01SourceType.MONGODB: DataKind.NOSQL,
            M01SourceType.S3_COMPATIBLE: DataKind.UNSTRUCTURED_FILE,
            M01SourceType.GOOGLE_DRIVE: DataKind.UNSTRUCTURED_FILE,
        }.get(source_type)
        try:
            connector_action = ConnectorAction(action)
        except ValueError:
            return ConnectorActionDecisionFact(
                connector_key,
                action,
                False,
                "L1-CONNECTOR-ACTION-UNKNOWN",
                "connector action is not recognized",
                frozenset(),
            )
        binding = self._catalog.select_for_new_config(SourceType(source_type.value), 1)
        decision = self._definitions.evaluate(
            connector_key,
            connector_action,
            compatible_binding=binding is not None,
            requested_data_kind=data_kind,
        )
        return ConnectorActionDecisionFact(
            connector_key,
            action,
            decision.allowed,
            decision.code,
            decision.reason,
            frozenset(item.value for item in decision.allowed_actions),
        )


def _fact(descriptor: object) -> AdapterDescriptorFact:
    from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
        AdapterDescriptor,
    )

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
