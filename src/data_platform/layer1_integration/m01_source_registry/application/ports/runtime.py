"""Runtime ports used by M01 without binding its domain to infrastructure."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.events import OutboxFact


class Uuid7Generator(Protocol):
    def __call__(self) -> UUID: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class EventPublisher(Protocol):
    def publish(self, event: OutboxFact) -> None: ...
