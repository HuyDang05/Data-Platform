"""Transport-neutral M01 message ports."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeliveryIntent:
    organization_id: str
    command_id: UUID
    step_run_id: UUID
    payload: bytes
    semantic_effect_key: str
    attempt: int
    fencing_token: int
    next_attempt_at: datetime


class CommandPublisher(Protocol):
    def publish(self, intent: DeliveryIntent) -> None: ...


class DeliveryStore(Protocol):
    def claim_pending(self, *, limit: int) -> tuple[DeliveryIntent, ...]: ...
    def mark_published(self, intent: DeliveryIntent) -> None: ...
    def reschedule(self, intent: DeliveryIntent, *, reason_code: str) -> None: ...


__all__ = ["CommandPublisher", "DeliveryIntent", "DeliveryStore"]
