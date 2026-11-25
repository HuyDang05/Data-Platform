"""Injectable safe runtime adapters."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar
from uuid import UUID

from uuid6 import uuid7

T = TypeVar("T")


class SystemRuntime:
    def __init__(
        self,
        *,
        wake: Callable[[str, UUID], None],
        publish: Callable[[dict[str, Any]], None],
        emit_metric: Callable[[str, float, dict[str, str]], None],
    ) -> None:
        self._wake = wake
        self._publish = publish
        self._emit_metric = emit_metric

    def now(self) -> datetime:
        return datetime.now(UTC)

    def uuid7(self) -> UUID:
        return uuid7()

    def wake(self, task: str, resource_id: UUID) -> None:
        self._wake(task, resource_id)

    def publish(self, event: dict[str, Any]) -> None:
        self._publish(event)

    def metric(self, name: str, value: float, labels: dict[str, str]) -> None:
        self._emit_metric(name, value, labels)

    def bounded(self, operation: Callable[[], T], timeout_seconds: int) -> T:
        if timeout_seconds <= 0:
            raise TimeoutError("execution budget expired")
        return operation()
