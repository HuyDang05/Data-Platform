"""Map pure compatibility results to the public report contract."""

from data_platform.layer1_integration.m02_connector_adapters.contracts.v1 import (
    AdapterCompatibilityReportV1,
    CompatibilityDecision,
    CompatibilityDimensionName,
    CompatibilityDimensionV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.compatibility import (
    CompatibilityRequirement,
    assess_compatibility,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterDescriptor,
)

from .models import pin_to_contract


def assess_adapter_compatibility(
    descriptor: AdapterDescriptor, requirement: CompatibilityRequirement
) -> AdapterCompatibilityReportV1:
    result = assess_compatibility(descriptor, requirement)
    dimensions = (
        CompatibilityDimensionV1(
            dimension=CompatibilityDimensionName.STATUS,
            compatible=not result.reasons,
            reason_code=result.reasons[0] if result.reasons else None,
        ),
    )
    return AdapterCompatibilityReportV1(
        adapter_pin=pin_to_contract(requirement.pin),
        decision=CompatibilityDecision(result.decision.value),
        dimensions=dimensions,
        reason_codes=frozenset(result.reasons),
        warnings=result.warnings,
    )
