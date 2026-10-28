"""Reference-only M01 status messaging port."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class StatusIntent:
    organization_id: str
    command_id: UUID
    state: str
    reason_code: str | None
    checkpoint_reference_id: UUID | None
    output_reference_id: UUID | None
    effect_receipt_id: str | None


class StatusPublisher(Protocol):
    def publish(self, intent: StatusIntent) -> None: ...


__all__ = ["StatusIntent", "StatusPublisher"]
