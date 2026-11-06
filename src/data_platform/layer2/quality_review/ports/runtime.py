from datetime import datetime
from typing import Protocol


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class EventPort(Protocol):
    def enqueue(self, event_type: str, aggregate_id: str, payload_ref: str) -> None: ...


class AuditPort(Protocol):
    def record(self, action: str, target_id: str, reason_code: str) -> None: ...


__all__ = ["AuditPort", "ClockPort", "EventPort"]
