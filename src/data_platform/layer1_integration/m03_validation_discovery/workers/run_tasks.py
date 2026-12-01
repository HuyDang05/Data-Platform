"""Celery shells for durable validation and discovery runs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from celery import Celery


def register_run_tasks(
    celery: Celery,
    validation_handler: Callable[[UUID], None],
    discovery_handler: Callable[[UUID], None],
) -> tuple[Any, Any]:
    @celery.task(name="layer1.m03.execute_validation", acks_late=True, max_retries=5)  # type: ignore[untyped-decorator]
    def execute_validation(run_id: str) -> None:
        validation_handler(UUID(run_id))

    @celery.task(name="layer1.m03.execute_discovery", acks_late=True, max_retries=5)  # type: ignore[untyped-decorator]
    def execute_discovery(run_id: str) -> None:
        discovery_handler(UUID(run_id))

    return execute_validation, execute_discovery
