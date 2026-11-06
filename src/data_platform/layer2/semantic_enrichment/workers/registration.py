"""Stable M06 task names; registration remains an explicit composition decision."""

from collections.abc import Callable
from typing import Any, Protocol


class TaskDecorator(Protocol):
    def __call__(self, handler: Callable[[dict[str, object]], object]) -> object: ...


class CeleryTaskRegistry(Protocol):
    def task(self, **options: Any) -> TaskDecorator: ...


TASK_NAMES = {
    "consume": "layer2.m06.consume_semantic_step",
    "apply_review": "layer2.m06.apply_semantic_review",
}


def register_semantic_tasks(
    celery: CeleryTaskRegistry,
    handlers: dict[str, Callable[[dict[str, object]], object]],
) -> frozenset[str]:
    if set(handlers) != set(TASK_NAMES):
        raise ValueError("M06 task handlers must match the reviewed operation set")
    for operation, task_name in TASK_NAMES.items():
        celery.task(
            name=task_name,
            queue="layer2.m06.semantic-enrichment.v1",
            acks_late=True,
            ignore_result=True,
        )(handlers[operation])
    return frozenset(TASK_NAMES.values())


__all__ = ["TASK_NAMES", "register_semantic_tasks"]
