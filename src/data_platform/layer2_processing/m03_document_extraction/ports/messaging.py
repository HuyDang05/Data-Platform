"""Reference-only command and status transport ports."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class StatusIntent:
    organization_id: str
    status_id: UUID
    command_id: UUID
    payload: bytes
    digest: str
    occurred_at: datetime


class CommandConsumer(Protocol):
    def receive(self) -> bytes | None: ...
    def acknowledge(self) -> None: ...


class StatusPublisher(Protocol):
    def publish(self, intent: StatusIntent) -> None: ...


__all__ = ["CommandConsumer", "StatusIntent", "StatusPublisher"]
