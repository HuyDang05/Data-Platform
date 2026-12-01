"""Immutable adapter catalog behavior."""

import pytest

from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterDescriptor,
    AdapterPin,
    AdapterStatus,
    SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.registry import AdapterCatalog


def test_selects_highest_enabled_minor_and_resolves_only_exact(binding: AdapterBinding) -> None:
    older = AdapterBinding(
        AdapterDescriptor(
            "postgresql",
            "1.2.0",
            SourceType.POSTGRESQL,
            "b" * 64,
            AdapterStatus.ENABLED,
            binding.descriptor.capabilities,
            frozenset({"1.0"}),
        ),
        object,
    )
    catalog = AdapterCatalog((older, binding))
    selected = catalog.select_for_new_config(SourceType.POSTGRESQL, 1)
    assert selected == binding.descriptor
    assert catalog.resolve_exact(SourceType.POSTGRESQL, binding.descriptor.pin) == binding
    assert (
        catalog.resolve_exact(SourceType.POSTGRESQL, AdapterPin("postgresql", "1.4.3", "a" * 64))
        is None
    )


def test_rejects_duplicate_and_conflicting_checksum(binding: AdapterBinding) -> None:
    with pytest.raises(ValueError, match="duplicate"):
        AdapterCatalog((binding, binding))
    conflict = AdapterBinding(
        AdapterDescriptor(
            binding.descriptor.key,
            binding.descriptor.version,
            SourceType.MONGODB,
            "c" * 64,
            AdapterStatus.ENABLED,
            binding.descriptor.capabilities,
            frozenset({"1.0"}),
        ),
        object,
    )
    with pytest.raises(ValueError, match="checksum"):
        AdapterCatalog((binding, conflict))
