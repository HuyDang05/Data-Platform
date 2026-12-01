"""Bounded Celery shells for M03 maintenance work."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from celery import Celery


def register_maintenance_tasks(
    celery: Celery,
    handlers: dict[str, Callable[[int], int]],
) -> tuple[Any, ...]:
    registered: list[Any] = []
    for name in ("consume_revoke", "expire_references", "cleanup_retention", "dispatch_outbox"):
        handler = handlers[name]

        @celery.task(name=f"layer1.m03.{name}", acks_late=True, max_retries=5)  # type: ignore[untyped-decorator]
        def task(limit: int = 100, _handler: Callable[[int], int] = handler) -> int:
            if not 1 <= limit <= 1000:
                raise ValueError("maintenance batch must be 1..1000")
            return _handler(limit)

        registered.append(task)
    return tuple(registered)
