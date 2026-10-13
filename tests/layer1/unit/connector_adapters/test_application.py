"""L1-M02 application mappings and facade behavior."""

from uuid import UUID

from data_platform.layer1.connector_adapters.application.descriptor_reader import (
    CatalogDescriptorReader,
)
from data_platform.layer1.connector_adapters.application.normalize_discovery import (
    normalize_discovery,
)
from data_platform.layer1.connector_adapters.application.ports import ValidationProviderFact
from data_platform.layer1.connector_adapters.application.validate_technical_facts import (
    normalize_validation,
)
from data_platform.layer1.connector_adapters.contracts.v1 import ValidationOperation
from data_platform.layer1.connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1.connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    TechnicalItemKind,
)
from data_platform.layer1.source_registry.domain.configuration import AdapterPin as M01Pin
from data_platform.layer1.source_registry.domain.enums import SourceType as M01SourceType


def test_facade_selects_and_resolves_without_calling_factory(binding: object) -> None:
    catalog = AdapterCatalog((binding,))  # type: ignore[arg-type]
    facade = CatalogDescriptorReader(catalog)
    selected = facade.select_for_new_config(M01SourceType.POSTGRESQL, 1)
    assert selected is not None
    assert (
        facade.get_exact(
            M01SourceType.POSTGRESQL, M01Pin(selected.key, selected.version, selected.checksum)
        )
        == selected
    )


def test_validation_and_discovery_are_deterministic(descriptor: object) -> None:
    source_id, config_id, run_id = (UUID(int=index) for index in (1, 2, 3))
    validation = normalize_validation(
        pin=descriptor.pin,
        source_id=source_id,
        config_version_id=config_id,
        operation=ValidationOperation.VALIDATE_CONNECTION,
        facts=(ValidationProviderFact("Z", "AVAILABLE"), ValidationProviderFact("A", "AVAILABLE")),
    )  # type: ignore[attr-defined]
    assert [fact.name for fact in validation.facts] == ["A", "Z"]
    discovery = normalize_discovery(
        pin=descriptor.pin,
        source_id=source_id,
        config_version_id=config_id,
        run_id=run_id,
        items=(
            TechnicalItem(TechnicalItemKind.RELATION, "z"),
            TechnicalItem(TechnicalItemKind.RELATION, "a"),
        ),
    )  # type: ignore[attr-defined]
    assert [item.qualified_name for item in discovery.items] == ["a", "z"]
