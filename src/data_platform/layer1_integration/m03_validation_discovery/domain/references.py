"""Connector read-reference lifecycle invariants."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from .errors import InvalidTransition, ReferenceUnavailable

REFERENCE_TTL = timedelta(hours=24)


class ReferenceState(StrEnum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True, slots=True)
class ReadReference:
    reference_id: UUID
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    capabilities: frozenset[str]
    issued_at: datetime
    expires_at: datetime
    state: ReferenceState = ReferenceState.ACTIVE
    aggregate_version: int = 1
    terminal_reason: str | None = None

    def resolve(self, *, now: datetime, requested: set[str]) -> ReadReference:
        if self.state is not ReferenceState.ACTIVE or now >= self.expires_at:
            raise ReferenceUnavailable("reference is terminal")
        if not requested <= self.capabilities:
            raise ReferenceUnavailable("requested capability is not allowed")
        return self

    def revoke(self, reason: str) -> ReadReference:
        if self.state is not ReferenceState.ACTIVE:
            return self
        return replace(
            self,
            state=ReferenceState.REVOKED,
            terminal_reason=reason,
            aggregate_version=self.aggregate_version + 1,
        )

    def expire(self, now: datetime) -> ReadReference:
        if self.state is ReferenceState.ACTIVE and now >= self.expires_at:
            return replace(
                self,
                state=ReferenceState.EXPIRED,
                terminal_reason="TTL_EXPIRED",
                aggregate_version=self.aggregate_version + 1,
            )
        return self


def issue_reference(
    *,
    reference_id: UUID,
    source_id: UUID,
    config_version_id: UUID,
    manifest_id: UUID,
    capabilities: set[str],
    allowed_capabilities: set[str],
    now: datetime,
) -> ReadReference:
    if not capabilities or not capabilities <= allowed_capabilities:
        raise InvalidTransition("reference capabilities must be a non-empty allowed subset")
    return ReadReference(
        reference_id,
        source_id,
        config_version_id,
        manifest_id,
        frozenset(capabilities),
        now,
        now + REFERENCE_TTL,
    )
