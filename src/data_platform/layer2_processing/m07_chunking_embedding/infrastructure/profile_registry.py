"""Pinned profile and capability registry with explicit blockers."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.policies import EmbeddingProfile, satisfies_real_gate
from ..ports.embedding import EmbeddingProviderPort, ProviderCapability


@dataclass(frozen=True, slots=True)
class ProfileRegistration:
    profile: EmbeddingProfile
    provider: EmbeddingProviderPort


class ProfileRegistry:
    def __init__(self, registrations: tuple[ProfileRegistration, ...] = ()) -> None:
        self._items = {item.profile.profile_root: item for item in registrations}

    def resolve(self, profile_root: str) -> ProfileRegistration | None:
        return self._items.get(profile_root)

    def capability(self, profile_root: str, *, require_real: bool = False) -> ProviderCapability:
        registration = self.resolve(profile_root)
        if registration is None:
            return ProviderCapability(False, "MISSING", None, "L2-EMBEDDING-PROFILE-MISSING")
        capability = registration.provider.capability()
        if require_real and not satisfies_real_gate(capability.execution_kind):
            return ProviderCapability(
                False,
                capability.execution_kind,
                capability.profile_fingerprint,
                "TEST_FAKE_NOT_REAL",
            )
        return capability


__all__ = ["ProfileRegistration", "ProfileRegistry"]
