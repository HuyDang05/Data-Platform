"""Bounded worker shell for M01 outbox delivery."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celery import Celery

from data_platform.layer1.source_registry.infrastructure.outbox_dispatcher import OutboxDispatcher

OUTBOX_TASK_NAME = "layer1.m01.dispatch_outbox"


def register_outbox_task(
    celery: Celery,
    dispatcher_factory: Callable[[], OutboxDispatcher],
    *,
    task_name: str = OUTBOX_TASK_NAME,
) -> Any:
    @celery.task(name=task_name, acks_late=True, max_retries=5)  # type: ignore[untyped-decorator]
    def dispatch_source_registry_outbox() -> int:
        return dispatcher_factory().dispatch(datetime.now(UTC))

    return dispatch_source_registry_outbox
