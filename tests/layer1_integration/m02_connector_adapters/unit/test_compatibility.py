"""Compatibility decisions never mutate a pin."""

from dataclasses import replace

from data_platform.layer1_integration.m02_connector_adapters.domain.compatibility import (
    CompatibilityDecision,
    CompatibilityRequirement,
    assess_compatibility,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterCapability,
    AdapterDescriptor,
    AdapterStatus,
    SourceType,
)


def test_compatibility_matrix(descriptor: AdapterDescriptor) -> None:
    requirement = CompatibilityRequirement(
        SourceType.POSTGRESQL,
        descriptor.pin,
        "1.0",
        "1.0",
        "postgresql-14",
        "3.12",
        AdapterCapability.READ_RECORDS,
    )
    assert (
        assess_compatibility(descriptor, requirement).decision is CompatibilityDecision.COMPATIBLE
    )
    deprecated = replace(descriptor, status=AdapterStatus.DEPRECATED, deprecation_warning="migrate")
    assert (
        assess_compatibility(deprecated, requirement).decision is CompatibilityDecision.DEPRECATED
    )
    broken = replace(requirement, config_version="2.0")
    assert assess_compatibility(descriptor, broken).decision is CompatibilityDecision.INCOMPATIBLE
    assert requirement.pin == descriptor.pin
