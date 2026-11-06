"""Deterministic current-access and outbound dispatch policy adapter."""

from __future__ import annotations


class PolicySecurityAdapter:
    def __init__(
        self,
        *,
        grants: frozenset[tuple[str, str, str, str]],
        revoked: frozenset[tuple[str, str]] = frozenset(),
        attestations: frozenset[str] = frozenset(),
        allowed_providers: frozenset[tuple[str, str]] = frozenset(),
    ) -> None:
        self._grants = grants
        self._revoked = revoked
        self._attestations = attestations
        self._allowed_providers = allowed_providers

    def authorize(
        self, *, organization_id: str, access_partition: str, subject_id: str, action: str
    ) -> bool:
        return (organization_id, access_partition, subject_id, action) in self._grants

    def is_revoked(self, *, organization_id: str, access_partition: str) -> bool:
        return (organization_id, access_partition) in self._revoked

    def verify_masking_attestation(self, attestation_ref: str) -> bool:
        return attestation_ref in self._attestations

    def allow_provider(
        self, *, organization_id: str, provider_id: str, external: bool, sensitivity: str
    ) -> bool:
        if external and sensitivity == "RESTRICTED":
            return False
        return (organization_id, provider_id) in self._allowed_providers


__all__ = ["PolicySecurityAdapter"]
