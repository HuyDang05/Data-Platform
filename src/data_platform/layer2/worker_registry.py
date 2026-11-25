"""Explicit shared-runtime registration for Layer 2 module step workers.

Registration proves that Celery can resolve a stable task name to a module-owned
queue and handler.  It does not by itself claim that the module's process-level
handler can produce a sealed output; management reports that separately.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol


class TaskDecorator(Protocol):
    def __call__(self, handler: Callable[[str], object]) -> Callable[[str], object]: ...


class CeleryTaskRegistry(Protocol):
    def task(self, **options: Any) -> TaskDecorator: ...


@dataclass(frozen=True, slots=True)
class StepWorkerRoute:
    module: str
    task_name: str
    queue: str


M06_SEMANTIC_WORKER_ROUTE = StepWorkerRoute(
    "L2-M06",
    "layer2.m06.consume_semantic_step",
    "layer2.m06.semantic-enrichment.v1",
)

M07_CHUNKING_WORKER_ROUTE = StepWorkerRoute(
    "L2-M07",
    "layer2.m07.plan_chunk_set",
    "layer2.m07.chunking-embedding.v1",
)

M08_QUALITY_WORKER_ROUTE = StepWorkerRoute(
    "L2-M08",
    "layer2.m08.validate_quality",
    "layer2.m08.quality-review.v1",
)


BASE_LAYER2_STEP_WORKER_ROUTES: dict[str, StepWorkerRoute] = {
    "L2-M03": StepWorkerRoute(
        "L2-M03",
        "layer2.m03.process_step",
        "layer2.m03.document-extraction.v1",
    ),
    "L2-M04": StepWorkerRoute(
        "L2-M04",
        "layer2.m04.process_step",
        "layer2.m04.normalization.v1",
    ),
    "L2-M05": StepWorkerRoute(
        "L2-M05",
        "layer2.m05.process_step",
        "layer2.m05.entity-resolution.v1",
    ),
}
LAYER2_STEP_WORKER_ROUTES = BASE_LAYER2_STEP_WORKER_ROUTES


def configured_step_worker_routes(
    readiness: Mapping[str, bool] | None = None,
) -> dict[str, StepWorkerRoute]:
    """Return the exact route set; extended modules appear only when actually ready."""
    routes = dict(BASE_LAYER2_STEP_WORKER_ROUTES)
    enabled = readiness or {}
    for module, route in (
        ("L2-M06", M06_SEMANTIC_WORKER_ROUTE),
        ("L2-M07", M07_CHUNKING_WORKER_ROUTE),
        ("L2-M08", M08_QUALITY_WORKER_ROUTE),
    ):
        if enabled.get(module, False):
            routes[module] = route
    return routes


def register_layer2_step_workers(
    celery: CeleryTaskRegistry,
    handlers: Mapping[str, Callable[[str], object]],
    *,
    routes: Mapping[str, StepWorkerRoute] | None = None,
) -> frozenset[str]:
    """Register the exact configured entry-task set or fail before partial activation."""
    selected = dict(routes or BASE_LAYER2_STEP_WORKER_ROUTES)
    missing = sorted(set(selected).difference(handlers))
    if missing:
        raise ValueError(f"missing Layer 2 step worker handlers: {', '.join(missing)}")
    extra = sorted(set(handlers).difference(selected))
    if extra:
        raise ValueError(f"unknown Layer 2 step worker handlers: {', '.join(extra)}")
    for module, route in selected.items():
        retry_options = (
            {
                "autoretry_for": (Exception,),
                "retry_backoff": True,
                "retry_kwargs": {"max_retries": 3},
            }
            if module == "L2-M04"
            else {}
        )
        celery.task(
            name=route.task_name,
            queue=route.queue,
            acks_late=True,
            ignore_result=True,
            **retry_options,
        )(handlers[module])
    return frozenset(selected)


__all__ = [
    "BASE_LAYER2_STEP_WORKER_ROUTES",
    "LAYER2_STEP_WORKER_ROUTES",
    "M06_SEMANTIC_WORKER_ROUTE",
    "M07_CHUNKING_WORKER_ROUTE",
    "M08_QUALITY_WORKER_ROUTE",
    "StepWorkerRoute",
    "configured_step_worker_routes",
    "register_layer2_step_workers",
]
