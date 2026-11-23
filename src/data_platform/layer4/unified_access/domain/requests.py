"""Trusted, normalized execution inputs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from .errors import AccessDenied, DeadlineExceeded, InvariantViolation


@dataclass(frozen=True, slots=True)
class VerifiedPrincipal:
    principal_id: str
    organization_id: str
    roles: tuple[str, ...] = ()
    scopes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QueryIntent:
    request_id: str
    correlation_id: str
    organization_id: str
    purpose: str
    mode: str
    scopes: tuple[str, ...]
    deadline: datetime

    def __post_init__(self) -> None:
        if not self.scopes or len(self.scopes) != len(set(self.scopes)):
            raise InvariantViolation("scopes must be non-empty and unique")
        if self.deadline.tzinfo is None:
            raise InvariantViolation("deadline must be timezone-aware")

    def trust(self, principal: VerifiedPrincipal, now: datetime) -> TrustedQueryContext:
        if principal.organization_id != self.organization_id:
            raise AccessDenied("organization is concealed")
        if now.astimezone(UTC) >= self.deadline.astimezone(UTC):
            raise DeadlineExceeded("deadline already expired")
        return TrustedQueryContext(intent=self, principal=principal)


@dataclass(frozen=True, slots=True)
class TrustedQueryContext:
    intent: QueryIntent
    principal: VerifiedPrincipal


__all__ = ["QueryIntent", "TrustedQueryContext", "VerifiedPrincipal"]
