"""Policy authority validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .fingerprints import normalize_checksum
from .grants import GrantSet, Obligation, normalize_obligations


@dataclass(frozen=True, slots=True)
class Policy:
    policy_id: str
    revision: int
    checksum: str
    organization_id: str
    effective_from: datetime
    effective_until: datetime
    active: bool
    revoked_at: datetime | None
    purposes: tuple[str, ...]
    grants: GrantSet
    obligations: tuple[Obligation, ...] = ()

    def __post_init__(self) -> None:
        if not self.policy_id or self.revision < 1 or not self.organization_id:
            raise ValueError("invalid policy identity")
        if self.effective_until <= self.effective_from:
            raise ValueError("invalid policy window")
        object.__setattr__(self, "checksum", normalize_checksum(self.checksum))
        object.__setattr__(self, "purposes", tuple(sorted(set(self.purposes))))
        object.__setattr__(self, "obligations", normalize_obligations(self.obligations))

    def is_eligible(self, now: datetime) -> bool:
        return (
            self.active
            and self.revoked_at is None
            and self.effective_from <= now < self.effective_until
        )
