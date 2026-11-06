"""Immutable tenant-scoped M06 policy and model profile registry."""

from data_platform.layer2.semantic_enrichment.ports.policies import ModelProfile, RegistryBinding


class InMemoryPolicyRegistry:
    def __init__(self) -> None:
        self._bindings: dict[tuple[str, str, str], RegistryBinding] = {}
        self._profiles: dict[tuple[str, str], ModelProfile] = {}

    def register(self, kind: str, value: RegistryBinding) -> None:
        key = (kind, value.organization_id, value.checksum)
        prior = self._bindings.get(key)
        if prior is not None and prior != value:
            raise ValueError("immutable registry binding collision")
        self._bindings[key] = value

    def register_profile(self, checksum: str, value: ModelProfile) -> None:
        key = (value.organization_id, checksum)
        prior = self._profiles.get(key)
        if prior is not None and prior != value:
            raise ValueError("immutable model profile collision")
        self._profiles[key] = value

    def _resolve(self, kind: str, organization_id: str, checksum: str) -> RegistryBinding:
        try:
            value = self._bindings[(kind, organization_id, checksum)]
        except KeyError as error:
            raise ValueError(f"{kind} binding is not available") from error
        if value.state != "APPROVED":
            raise ValueError(f"{kind} binding is not approved")
        return value

    def resolve_context(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("context", organization_id, checksum)

    def resolve_policy(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("policy", organization_id, checksum)

    def resolve_schema(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("schema", organization_id, checksum)

    def resolve_calibration(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("calibration", organization_id, checksum)

    def resolve_profile(self, organization_id: str, checksum: str) -> ModelProfile:
        try:
            return self._profiles[(organization_id, checksum)]
        except KeyError as error:
            raise ValueError("model profile is not pinned") from error


__all__ = ["InMemoryPolicyRegistry"]
