"""Redacted audit and bounded retry ports."""

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol


class AuditSink(Protocol):
    def emit(self, event: str, fields: Mapping[str, str | int | bool | None]) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class RetryBudget(Protocol):
    def can_retry(self, attempt: int, elapsed_ms: int) -> bool: ...


__all__ = ["AuditSink", "Clock", "RetryBudget"]
