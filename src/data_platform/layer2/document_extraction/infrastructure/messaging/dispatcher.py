"""Bounded claim/publish/ack dispatcher for the M03 status outbox."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer2.document_extraction.ports import StatusIntent, StatusPublisher


@dataclass(frozen=True, slots=True)
class OutboxClaim:
    organization_id: str
    status_id: UUID
    intent: StatusIntent


class OutboxClaims(Protocol):
    def claim(self, limit: int) -> tuple[OutboxClaim, ...]: ...
    def acknowledge(self, organization_id: str, status_id: UUID) -> None: ...
    def abandon(self, organization_id: str, status_id: UUID) -> None: ...


class OutboxDispatcher:
    def __init__(self, claims: OutboxClaims, publisher: StatusPublisher) -> None:
        self._claims = claims
        self._publisher = publisher

    def dispatch(self, *, limit: int = 100) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("outbox claim limit is bounded at 100")
        delivered = 0
        for claim in self._claims.claim(limit):
            try:
                self._publisher.publish(claim.intent)
            except Exception:
                self._claims.abandon(claim.organization_id, claim.status_id)
                continue
            self._claims.acknowledge(claim.organization_id, claim.status_id)
            delivered += 1
        return delivered


__all__ = ["OutboxClaim", "OutboxClaims", "OutboxDispatcher"]
