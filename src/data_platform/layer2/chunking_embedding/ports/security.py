"""Current authorization, masking and outbound policy ports."""

from __future__ import annotations

from typing import Protocol


class SecurityPort(Protocol):
    def authorize(
        self, *, organization_id: str, access_partition: str, subject_id: str, action: str
    ) -> bool: ...
    def is_revoked(self, *, organization_id: str, access_partition: str) -> bool: ...
    def verify_masking_attestation(self, attestation_ref: str) -> bool: ...
    def allow_provider(
        self, *, organization_id: str, provider_id: str, external: bool, sensitivity: str
    ) -> bool: ...


__all__ = ["SecurityPort"]
