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


def semantic_worker_route(*, exact_contracts_composed: bool) -> StepWorkerRoute | None:
    """Expose M06 only after its exact upstream and registry adapters are composed."""
    return M06_SEMANTIC_WORKER_ROUTE if exact_contracts_composed else None


def chunking_worker_route(
    *, exact_contracts_composed: bool, profile_available: bool, required_adapters_composed: bool
) -> StepWorkerRoute | None:
    """Expose M07 only when contracts, exact profile and adapters are ready."""
    return (
        M07_CHUNKING_WORKER_ROUTE
        if all((exact_contracts_composed, profile_available, required_adapters_composed))
        else None
    )


def quality_worker_route(
    *,
    exact_contracts_composed: bool,
    rule_bundle_available: bool,
    publication_bridge_available: bool,
    required_adapters_composed: bool,
) -> StepWorkerRoute | None:
    """Expose M08 only after exact rules, adapters and final bridge are composed."""
    return (
        M08_QUALITY_WORKER_ROUTE
        if all(
            (
                exact_contracts_composed,
                rule_bundle_available,
                publication_bridge_available,
                required_adapters_composed,
            )
        )
        else None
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
    "chunking_worker_route",
    "configured_step_worker_routes",
    "quality_worker_route",
    "register_layer2_step_workers",
    "semantic_worker_route",
]
