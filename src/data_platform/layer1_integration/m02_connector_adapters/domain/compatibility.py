"""Pure compatibility assessment for immutable adapter pins."""

from dataclasses import dataclass
from enum import StrEnum

from .descriptors import AdapterCapability, AdapterDescriptor, AdapterPin, AdapterStatus, SourceType


class CompatibilityDecision(StrEnum):
    COMPATIBLE = "COMPATIBLE"
    DEPRECATED = "DEPRECATED"
    INCOMPATIBLE = "INCOMPATIBLE"


@dataclass(frozen=True, slots=True)
class CompatibilityRequirement:
    source_type: SourceType
    pin: AdapterPin
    config_version: str
    manifest_version: str | None = None
    protocol_version: str | None = None
    runtime_version: str | None = None
    capability: AdapterCapability | None = None


@dataclass(frozen=True, slots=True)
class CompatibilityResult:
    decision: CompatibilityDecision
    reasons: tuple[str, ...]
    warnings: tuple[str, ...]


def assess_compatibility(
    descriptor: AdapterDescriptor, requirement: CompatibilityRequirement
) -> CompatibilityResult:
    reasons: list[str] = []
    if descriptor.source_type is not requirement.source_type:
        reasons.append("SOURCE_TYPE_MISMATCH")
    if descriptor.pin != requirement.pin:
        reasons.append("ADAPTER_IDENTITY_MISMATCH")
    if requirement.config_version not in descriptor.supported_config_versions:
        reasons.append("CONFIG_SCHEMA_UNSUPPORTED")
    if (
        requirement.manifest_version
        and requirement.manifest_version not in descriptor.supported_manifest_versions
    ):
        reasons.append("MANIFEST_SCHEMA_UNSUPPORTED")
    if (
        requirement.protocol_version
        and requirement.protocol_version not in descriptor.supported_protocol_versions
    ):
        reasons.append("PROTOCOL_UNSUPPORTED")
    if requirement.runtime_version and _version_tuple(requirement.runtime_version) < _version_tuple(
        descriptor.minimum_runtime_version
    ):
        reasons.append("RUNTIME_TOO_OLD")
    if requirement.capability and requirement.capability not in descriptor.capabilities:
        reasons.append("CAPABILITY_UNSUPPORTED")
    if descriptor.status is AdapterStatus.DISABLED:
        reasons.append("ADAPTER_DISABLED")
    warnings = (
        (descriptor.deprecation_warning or "adapter is deprecated",)
        if descriptor.status is AdapterStatus.DEPRECATED
        else ()
    )
    if reasons:
        decision = CompatibilityDecision.INCOMPATIBLE
    elif descriptor.status is AdapterStatus.DEPRECATED:
        decision = CompatibilityDecision.DEPRECATED
    else:
        decision = CompatibilityDecision.COMPATIBLE
    return CompatibilityResult(decision, tuple(reasons), warnings)


def _version_tuple(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.split("."))
    except ValueError:
        return (0,)
