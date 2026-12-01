"""Authoritative revoke and deny-overlay policy."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Revocation:
    manifest_id: str
    expected_version: int
    actor_role: str
    reason_code: str
    incident_ref: str
    propagation_state: str = "PENDING"

    def __post_init__(self) -> None:
        if self.actor_role not in {"SECURITY_ADMIN", "DATA_STEWARD"}:
            raise PermissionError("revoke role denied")
        if not self.reason_code or not self.incident_ref:
            raise ValueError("revoke reason and incident are required")

    @property
    def denied(self) -> bool:
        return True


__all__ = ["Revocation"]
