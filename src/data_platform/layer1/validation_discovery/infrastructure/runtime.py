"""Injectable safe runtime adapters."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ClassVar, TypeVar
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


class CeleryRuntime(SystemRuntime):
    """Concrete production task/event transport; it never executes providers inline."""

    TASK_NAMES: ClassVar[dict[str, str]] = {
        "m03.validation": "layer1.m03.execute_validation",
        "m03.discovery": "layer1.m03.execute_discovery",
    }

    def __init__(
        self, celery: Any, metric_sink: Callable[[str, float, dict[str, str]], None]
    ) -> None:
        self._celery = celery
        super().__init__(wake=self._wake_task, publish=self._publish_event, emit_metric=metric_sink)

    def _wake_task(self, task: str, resource_id: UUID) -> None:
        task_name = self.TASK_NAMES.get(task)
        if task_name is None:
            raise ValueError("unknown Layer 1 task")
        self._celery.send_task(task_name, args=[str(resource_id)], queue="layer1.m03.runs.v1")

    def _publish_event(self, event: dict[str, Any]) -> None:
        self._celery.send_task(
            "layer1.m03.publish_event", args=[event], queue="layer1.m03.events.v1"
        )
