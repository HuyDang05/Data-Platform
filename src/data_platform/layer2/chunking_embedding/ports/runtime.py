"""Safe runtime utilities."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdGenerator(Protocol):
    def new(self, prefix: str) -> str: ...


class AuditPort(Protocol):
    def record(self, event: str, fields: Mapping[str, str | int | bool | None]) -> None: ...


class MetricsPort(Protocol):
    def increment(self, metric: str, labels: Mapping[str, str], value: int = 1) -> None: ...


class QuotaPort(Protocol):
    def reserve(
        self, organization_id: str, *, items: int, tokens: int, bytes_count: int
    ) -> bool: ...


__all__ = ["AuditPort", "Clock", "IdGenerator", "MetricsPort", "QuotaPort"]
