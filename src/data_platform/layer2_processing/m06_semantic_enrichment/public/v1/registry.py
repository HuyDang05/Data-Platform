"""Public capability facade for pinned M06 registry objects."""

from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import (
    ModelProfile,
    PolicyRegistryPort,
    RegistryBinding,
)


class SemanticCapabilityRegistry:
    def __init__(self, registry: PolicyRegistryPort) -> None:
        self._registry = registry

    def context(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._registry.resolve_context(organization_id, checksum)

    def policy(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._registry.resolve_policy(organization_id, checksum)

    def schema(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._registry.resolve_schema(organization_id, checksum)

    def calibration(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._registry.resolve_calibration(organization_id, checksum)

    def profile(self, organization_id: str, checksum: str) -> ModelProfile:
        return self._registry.resolve_profile(organization_id, checksum)


__all__ = ["SemanticCapabilityRegistry"]
