"""M01-owned enforcement of M02 connector capability decisions."""

from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceType
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError


def require_connector_action(
    policies: AdapterDescriptorReader,
    source_type: SourceType,
    action: str,
) -> None:
    decision = policies.evaluate_connector_action(source_type, action)
    if decision.allowed:
        return
    raise SourceRegistryError(decision.code, decision.reason, status=422)
