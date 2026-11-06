"""Stable M07 worker task registration."""

from __future__ import annotations

from typing import Any

TASKS = {
    "plan": "layer2.m07.plan_chunk_set",
    "build": "layer2.m07.build_partition",
    "embed": "layer2.m07.embed_batch",
    "recover": "layer2.m07.recover_session",
    "seal": "layer2.m07.seal_set",
}
QUEUE = "layer2.m07.chunking-embedding.v1"


def register_workers(celery: Any, handlers: dict[str, Any]) -> frozenset[str]:
    if set(handlers) != set(TASKS):
        raise ValueError("M07 worker handler set must be exact")
    for operation, task_name in TASKS.items():
        celery.task(name=task_name, queue=QUEUE, acks_late=True, ignore_result=True)(
            handlers[operation]
        )
    return frozenset(TASKS.values())


__all__ = ["QUEUE", "TASKS", "register_workers"]
