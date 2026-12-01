"""Shared deterministic L1-M02 builders."""

import pytest

from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterStatus,
    SourceType,
)


@pytest.fixture
def descriptor() -> AdapterDescriptor:
    return AdapterDescriptor(
        "postgresql",
        "1.4.2",
        SourceType.POSTGRESQL,
        "a" * 64,
        AdapterStatus.ENABLED,
        frozenset(
            {
                AdapterCapability.VALIDATE_CONNECTION,
                AdapterCapability.DISCOVER_STRUCTURE,
                AdapterCapability.READ_RECORDS,
            }
        ),
        frozenset({"1.0"}),
        frozenset({"1.0"}),
        frozenset({"postgresql-14"}),
    )


@pytest.fixture
def binding(descriptor: AdapterDescriptor) -> AdapterBinding:
    return AdapterBinding(descriptor, object)
