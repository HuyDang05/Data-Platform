"""Deterministic runtime capabilities."""

from datetime import datetime
from typing import Protocol
from uuid import UUID


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdGenerator(Protocol):
    def new(self) -> UUID: ...


class DeadlineGuard(Protocol):
    def check(self, deadline_at: datetime) -> None: ...


__all__ = ["Clock", "DeadlineGuard", "IdGenerator"]
