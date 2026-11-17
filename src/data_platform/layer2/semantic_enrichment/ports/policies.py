"""Frozen context, policy, schema and model-profile registries."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class RegistryBinding:
    organization_id: str
    object_id: str
    version: int
    checksum: str
    state: str
    payload_ref: str | None = None


@dataclass(frozen=True, slots=True)
class ModelProfile:
    organization_id: str
    profile_id: str
    provider: str
    endpoint: str
    secret_ref: str
    model_digest: str
    tokenizer_digest: str
    prompt_digest: str
    timeout_seconds: int
    cost_ceiling_microunits: int
    allow_external: bool = False


class PolicyRegistryPort(Protocol):
    def resolve_context(self, organization_id: str, checksum: str) -> RegistryBinding: ...
    def resolve_policy(self, organization_id: str, checksum: str) -> RegistryBinding: ...
    def resolve_schema(self, organization_id: str, checksum: str) -> RegistryBinding: ...
    def resolve_calibration(self, organization_id: str, checksum: str) -> RegistryBinding: ...
    def resolve_profile(self, organization_id: str, checksum: str) -> ModelProfile: ...


class RegistryDocumentPort(Protocol):
    """Approved registry documents (the rules a pinned checksum stands for)."""

    def document(self, kind: str, organization_id: str, checksum: str) -> dict[str, Any]: ...
    def current(self, kind: str, organization_id: str) -> RegistryBinding | None: ...


__all__ = ["ModelProfile", "PolicyRegistryPort", "RegistryBinding", "RegistryDocumentPort"]
