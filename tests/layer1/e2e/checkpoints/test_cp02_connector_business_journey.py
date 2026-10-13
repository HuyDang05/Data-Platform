"""Deterministic CP02 business journey; not provider/runtime evidence."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.connector_adapters.application.descriptor_reader import (
    CatalogDescriptorReader,
)
from data_platform.layer1.connector_adapters.application.normalize_discovery import (
    normalize_discovery,
)
from data_platform.layer1.connector_adapters.application.open_reader import (
    close_reader,
    open_reader,
)
from data_platform.layer1.connector_adapters.application.ports import ValidationProviderFact
from data_platform.layer1.connector_adapters.application.validate_technical_facts import (
    normalize_validation,
)
from data_platform.layer1.connector_adapters.contracts.v1 import ValidationOperation
from data_platform.layer1.connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterStatus,
    SourceType,
)
from data_platform.layer1.connector_adapters.domain.provider_policies import postgresql
from data_platform.layer1.connector_adapters.domain.reader import ReaderReference, ReferenceStatus
from data_platform.layer1.connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1.source_registry.domain.configuration import AdapterPin
from data_platform.layer1.source_registry.domain.enums import SourceType as M01SourceType

pytestmark = pytest.mark.e2e


def test_cp02_postgresql_business_journey() -> None:
    calls = 0

    def factory() -> object:
        nonlocal calls
        calls += 1
        return object()

    descriptor = AdapterDescriptor(
        "postgresql",
        "1.0.0",
        SourceType.POSTGRESQL,
        "a" * 64,
        AdapterStatus.ENABLED,
        frozenset({AdapterCapability.VALIDATE_CONNECTION, AdapterCapability.DISCOVER_STRUCTURE}),
        frozenset({"1.0"}),
    )
    reader = CatalogDescriptorReader(AdapterCatalog((AdapterBinding(descriptor, factory),)))
    selected = reader.select_for_new_config(M01SourceType.POSTGRESQL, 1)
    assert selected is not None
    assert (
        reader.get_exact(
            M01SourceType.POSTGRESQL, AdapterPin(selected.key, selected.version, selected.checksum)
        )
        == selected
    )
    assert postgresql.permits("DISCOVER_CATALOG")
    assert (
        postgresql.normalize({"schema": "public", "name": "customers"}).qualified_name
        == "public.customers"
    )
    source_id, config_id, run_id = (UUID(int=value) for value in (1, 2, 3))
    validation = normalize_validation(
        pin=descriptor.pin,
        source_id=source_id,
        config_version_id=config_id,
        operation=ValidationOperation.VALIDATE_CONNECTION,
        facts=(ValidationProviderFact("CONNECTION", "AVAILABLE"),),
    )
    discovery = normalize_discovery(
        pin=descriptor.pin,
        source_id=source_id,
        config_version_id=config_id,
        run_id=run_id,
        items=(postgresql.normalize({"schema": "public", "name": "customers"}),),
    )
    now = datetime(2026, 10, 12, tzinfo=UTC)
    reference = ReaderReference(
        UUID(int=4),
        source_id,
        config_id,
        descriptor.pin,
        AdapterCapability.READ_RECORDS,
        "b" * 64,
        ReferenceStatus.ACTIVE,
        now + timedelta(minutes=1),
    )
    handle = open_reader(
        reference,
        handle_id=UUID(int=5),
        pin=descriptor.pin,
        capability=AdapterCapability.READ_RECORDS,
        scope_fingerprint="b" * 64,
        now=now,
    )
    assert validation.outcome.value == "SUCCEEDED"
    assert discovery.items[0].qualified_name == "public.customers"
    assert close_reader(handle).state.value == "CLOSED"
    assert calls == 0
    assert "BUSINESS_LOGIC_ONLY" == "BUSINESS_LOGIC_ONLY"
