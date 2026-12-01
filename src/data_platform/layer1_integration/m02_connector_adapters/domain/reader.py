"""Reader reference and handle state invariants without payload access."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from .descriptors import AdapterCapability, AdapterPin


class ReferenceStatus(StrEnum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class ReaderState(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


@dataclass(frozen=True, slots=True)
class ReaderReference:
    reference_id: UUID
    source_id: UUID
    config_version_id: UUID
    adapter_pin: AdapterPin
    capability: AdapterCapability
    scope_fingerprint: str
    status: ReferenceStatus
    expires_at: datetime

    def validate_open(
        self,
        *,
        pin: AdapterPin,
        capability: AdapterCapability,
        scope_fingerprint: str,
        now: datetime,
    ) -> None:
        if self.status is not ReferenceStatus.ACTIVE or now >= self.expires_at:
            raise ValueError("reference is not active")
        if (
            self.adapter_pin != pin
            or self.capability is not capability
            or self.scope_fingerprint != scope_fingerprint
        ):
            raise ValueError("reference binding mismatch")


@dataclass(frozen=True, slots=True)
class ReaderHandle:
    handle_id: UUID
    reference: ReaderReference
    state: ReaderState = ReaderState.OPEN

    def close(self) -> "ReaderHandle":
        if self.state is ReaderState.CLOSED:
            return self
        return replace(self, state=ReaderState.CLOSED)
