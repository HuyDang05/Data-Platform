"""Celery wiring between the L3-M04 coordinator and the M01/M02/M03 route executors.

M04 outbox → ``CeleryRoutePublisher`` → one store task per target module → executor → the
``RouteResultV1`` is sent to the M04 route-result task. A run that hits its deadline (``PARTIAL``)
re-enqueues the same route; it resumes from the M04 checkpoint, so progress is never lost.
A target store whose task is not registered in this build raises, which leaves the outbox entry
deferred (the route stays ``QUEUED``) instead of publishing into a queue nobody consumes.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from celery import Celery
from pydantic import ValidationError

from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    ROUTE_BUNDLE_EVENT,
    ROUTE_DISPATCH_EVENT,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    M04_QUEUE,
    ROUTE_RESULT_TASK,
    ROUTE_RESULTS_TASK,
)

LOGGER = logging.getLogger("data_platform.layer3_storage.wiring.workers.routes")


@dataclass(frozen=True, slots=True)
class StoreRouteTask:
    store_module: str
    task_name: str
    queue: str


STORE_ROUTE_TASKS: dict[str, StoreRouteTask] = {
    "L3-M01": StoreRouteTask("L3-M01", "layer3.m01.route.v1", "layer3.m01.routes.v1"),
    "L3-M02": StoreRouteTask("L3-M02", "layer3.m02.route.v1", "layer3.m02.routes.v1"),
    "L3-M03": StoreRouteTask("L3-M03", "layer3.m03.route.v1", "layer3.m03.routes.v1"),
}
#: Stores that accept route bundles (many single-page routes in one task).
STORE_BUNDLE_TASKS: dict[str, StoreRouteTask] = {
    "L3-M01": StoreRouteTask("L3-M01", "layer3.m01.route-bundle.v1", "layer3.m01.routes.v1"),
}
ROUTE_TASK_PAYLOAD = "data-platform.l3.m04.materialization-route.v1"


class RouteRun(Protocol):
    @property
    def status(self) -> str: ...

    @property
    def result(self) -> RouteResultV1 | None: ...

    def as_dict(self) -> dict[str, object]: ...


RouteExecutor = Callable[[MaterializationRouteV1], RouteRun]
BundleExecutor = Callable[[list[MaterializationRouteV1]], list[Any]]
RouteResultReporter = Callable[[RouteResultV1], None]
RouteResultsReporter = Callable[[list[RouteResultV1]], None]


class StoreNotRegistered(RuntimeError):
    def __init__(self, store_module: str) -> None:
        super().__init__(f"L3_STORE_ROUTE_TASK_NOT_REGISTERED:{store_module}")
        self.store_module = store_module


class CeleryRoutePublisher:
    """The M04 outbox publisher; it only targets store tasks this build registered."""

    def __init__(self, celery: Celery) -> None:
        self._celery = celery
        self._enabled: set[str] = set()
        self._bundles: set[str] = set()

    def enable_bundles(self, store_module: str) -> None:
        if store_module not in STORE_BUNDLE_TASKS:
            raise ValueError("store does not accept route bundles")
        self._bundles.add(store_module)

    def enable(self, store_module: str) -> None:
        if store_module not in STORE_ROUTE_TASKS:
            raise ValueError("unknown Layer 3 store module")
        self._enabled.add(store_module)

    @property
    def enabled(self) -> frozenset[str]:
        return frozenset(self._enabled)

    def __call__(self, event_type: str, payload: Mapping[str, Any]) -> None:
        if event_type not in {ROUTE_DISPATCH_EVENT, ROUTE_BUNDLE_EVENT}:
            raise ValueError("unsupported Layer 3 outbox event")
        target = str(payload.get("target_module"))
        if target not in self._enabled:
            raise StoreNotRegistered(target)
        if event_type == ROUTE_BUNDLE_EVENT:
            if target not in self._bundles:
                raise StoreNotRegistered(target)  # the outbox row is deferred, never dropped
            bundle = STORE_BUNDLE_TASKS[target]
            self._celery.send_task(
                bundle.task_name, args=[dict(payload)], queue=bundle.queue, ignore_result=True
            )
            return
        task = STORE_ROUTE_TASKS[target]
        self._celery.send_task(
            task.task_name, args=[dict(payload)], queue=task.queue, ignore_result=True
        )


def celery_route_result_reporter(celery: Celery) -> RouteResultReporter:
    def report(result: RouteResultV1) -> None:
        celery.send_task(
            ROUTE_RESULT_TASK,
            args=[result.model_dump(mode="json")],
            queue=M04_QUEUE,
            ignore_result=True,
        )

    return report


def celery_route_results_reporter(celery: Celery) -> RouteResultsReporter:
    def report(results: list[RouteResultV1]) -> None:
        if results:
            celery.send_task(
                ROUTE_RESULTS_TASK,
                args=[[result.model_dump(mode="json") for result in results]],
                queue=M04_QUEUE,
                ignore_result=True,
            )

    return report


def register_store_bundle_task(
    celery: Celery,
    store_module: str,
    execute: BundleExecutor,
    *,
    report: RouteResultsReporter,
    max_retries: int = 5,
) -> StoreRouteTask:
    """Register the store's bundle task: one message, many routes, one results message."""
    if store_module not in STORE_BUNDLE_TASKS:
        raise ValueError("store does not accept route bundles")
    task = STORE_BUNDLE_TASKS[store_module]
    single = STORE_ROUTE_TASKS[store_module]

    @celery.task(  # type: ignore[untyped-decorator]
        name=task.task_name,
        shared=False,
        queue=task.queue,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": max_retries},
        # A bundle falls back to the single path route by route when needed: allow for it.
        soft_time_limit=280.0,
        time_limit=300.0,
    )
    def run_bundle(raw: Mapping[str, Any]) -> dict[str, object]:
        routes: list[MaterializationRouteV1] = []
        rejected = 0
        for item in raw.get("routes", ()) or ():
            try:
                route = MaterializationRouteV1.model_validate(item)
            except ValidationError:
                rejected += 1
                continue
            if route.target_module != store_module:
                rejected += 1
                continue
            routes.append(route)
        if rejected:
            LOGGER.warning("l3_bundle_routes_rejected store=%s count=%s", store_module, rejected)
        runs = execute(routes)
        results: list[RouteResultV1] = []
        continued = 0
        for route, run in zip(routes, runs, strict=True):
            if run.status == "PARTIAL":  # resumes alone from its checkpoint
                celery.send_task(
                    single.task_name,
                    args=[route.model_dump(mode="json")],
                    queue=single.queue,
                    ignore_result=True,
                )
                continued += 1
            elif run.result is not None:
                results.append(run.result)
        report(results)
        statuses: dict[str, int] = {}
        for run in runs:
            statuses[run.status] = statuses.get(run.status, 0) + 1
        return {"routes": len(routes), "statuses": statuses, "continued": continued}

    return task


def register_store_route_task(
    celery: Celery,
    store_module: str,
    execute: RouteExecutor,
    *,
    report: RouteResultReporter,
    max_retries: int = 5,
    soft_time_limit: float = 280.0,
    hard_time_limit: float = 300.0,
) -> StoreRouteTask:
    """Register the store's route task; executors never raise for business outcomes.

    The limits cap one run, not the write budget: a resumed multi-page M01 run re-reads its
    committed Layer 2 pages before its 60 s write budget starts, so the cap matches the bundle
    task (280/300 s) instead of cutting such a run mid-write.
    """
    if store_module not in STORE_ROUTE_TASKS:
        raise ValueError("unknown Layer 3 store module")
    if not 1 <= max_retries <= 10 or not 0 < soft_time_limit < hard_time_limit <= 300:
        raise ValueError("invalid Layer 3 route worker retry/deadline budget")
    task = STORE_ROUTE_TASKS[store_module]

    @celery.task(  # type: ignore[untyped-decorator]
        name=task.task_name,
        shared=False,
        queue=task.queue,
        acks_late=True,
        ignore_result=True,
        # Only infrastructure failures (broker publish, report) reach Celery's retry.
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": max_retries},
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
    )
    def run_route(raw: Mapping[str, object]) -> dict[str, object]:
        try:
            route = MaterializationRouteV1.model_validate(raw)
        except ValidationError:
            LOGGER.warning("l3_route_rejected store=%s reason=INVALID_ROUTE", store_module)
            return {"status": "REJECTED", "error_code": "L3-ROUTE-INVALID"}
        if route.target_module != store_module:
            LOGGER.warning("l3_route_rejected store=%s reason=FOREIGN_ROUTE", store_module)
            return {"status": "REJECTED", "error_code": "L3-ROUTE-FOREIGN"}
        run = execute(route)
        if run.status == "PARTIAL":
            # Deadline reached: continue in a fresh task from the durable M04 checkpoint.
            celery.send_task(task.task_name, args=[dict(raw)], queue=task.queue, ignore_result=True)
            return {**run.as_dict(), "continued": True}
        if run.result is None:
            raise RuntimeError("L3_ROUTE_EXECUTOR_RETURNED_NO_RESULT")
        report(run.result)
        return run.as_dict()

    return task


__all__ = [
    "ROUTE_TASK_PAYLOAD",
    "STORE_BUNDLE_TASKS",
    "STORE_ROUTE_TASKS",
    "BundleExecutor",
    "CeleryRoutePublisher",
    "RouteExecutor",
    "RouteResultReporter",
    "RouteResultsReporter",
    "RouteRun",
    "StoreNotRegistered",
    "StoreRouteTask",
    "celery_route_result_reporter",
    "celery_route_results_reporter",
    "register_store_bundle_task",
    "register_store_route_task",
]
