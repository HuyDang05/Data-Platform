"""Public policy/profile capability facade."""

from __future__ import annotations

from typing import Protocol

from ...ports.embedding import ProviderCapability
from .common import ExactRefV1, ExecutionKind
from .runtime import M07CapabilityV1


class CapabilityRegistry(Protocol):
    def capability(
        self, profile_root: str, *, require_real: bool = False
    ) -> ProviderCapability: ...


class M07RegistryV1:
    def __init__(self, registry: CapabilityRegistry) -> None:
        self._registry = registry

    def capability(
        self,
        *,
        chunk_policy_ref: ExactRefV1,
        embedding_profile_ref: ExactRefV1,
        require_real: bool = False,
    ) -> M07CapabilityV1:
        capability = self._registry.capability(
            embedding_profile_ref.checksum, require_real=require_real
        )
        blockers = () if capability.available else (capability.blocker or "CAPABILITY_UNAVAILABLE",)
        kind = (
            ExecutionKind(capability.execution_kind)
            if capability.execution_kind in {item.value for item in ExecutionKind}
            else None
        )
        return M07CapabilityV1(
            available=capability.available,
            execution_kind=kind,
            chunk_policy_ref=chunk_policy_ref if capability.available else None,
            embedding_profile_ref=embedding_profile_ref if capability.available else None,
            blocking_reasons=blockers,
        )


__all__ = ["M07RegistryV1"]
