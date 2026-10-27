"""Reference-only command/status messaging ports."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class StatusIntent:
    organization_id: str
    status_id: UUID
    command_id: UUID
    session_id: UUID
    payload: bytes
    digest: str
    occurred_at: datetime


class StatusPublisher(Protocol):
    def publish(self, intent: StatusIntent) -> None: ...


__all__ = ["StatusIntent", "StatusPublisher"]
