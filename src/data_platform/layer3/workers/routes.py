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

from data_platform.layer3.metadata_lineage.application.commands import ROUTE_DISPATCH_EVENT
from data_platform.layer3.metadata_lineage.public.v1 import MaterializationRouteV1, RouteResultV1
from data_platform.layer3.metadata_lineage.workers.tasks import M04_QUEUE, ROUTE_RESULT_TASK

LOGGER = logging.getLogger("data_platform.layer3.workers.routes")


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
ROUTE_TASK_PAYLOAD = "data-platform.l3.m04.materialization-route.v1"


class RouteRun(Protocol):
    @property
    def status(self) -> str: ...

    @property
    def result(self) -> RouteResultV1 | None: ...

    def as_dict(self) -> dict[str, object]: ...


RouteExecutor = Callable[[MaterializationRouteV1], RouteRun]
RouteResultReporter = Callable[[RouteResultV1], None]


class StoreNotRegistered(RuntimeError):
    def __init__(self, store_module: str) -> None:
        super().__init__(f"L3_STORE_ROUTE_TASK_NOT_REGISTERED:{store_module}")
        self.store_module = store_module


class CeleryRoutePublisher:
    """The M04 outbox publisher; it only targets store tasks this build registered."""

    def __init__(self, celery: Celery) -> None:
        self._celery = celery
        self._enabled: set[str] = set()

    def enable(self, store_module: str) -> None:
        if store_module not in STORE_ROUTE_TASKS:
            raise ValueError("unknown Layer 3 store module")
        self._enabled.add(store_module)

    @property
    def enabled(self) -> frozenset[str]:
        return frozenset(self._enabled)

    def __call__(self, event_type: str, payload: Mapping[str, Any]) -> None:
        if event_type != ROUTE_DISPATCH_EVENT:
            raise ValueError("unsupported Layer 3 outbox event")
        target = str(payload.get("target_module"))
        if target not in self._enabled:
            raise StoreNotRegistered(target)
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


def register_store_route_task(
    celery: Celery,
    store_module: str,
    execute: RouteExecutor,
    *,
    report: RouteResultReporter,
    max_retries: int = 5,
    soft_time_limit: float = 90.0,
    hard_time_limit: float = 120.0,
) -> StoreRouteTask:
    """Register the store's route task; executors never raise for business outcomes."""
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
    "STORE_ROUTE_TASKS",
    "CeleryRoutePublisher",
    "RouteExecutor",
    "RouteResultReporter",
    "RouteRun",
    "StoreNotRegistered",
    "StoreRouteTask",
    "celery_route_result_reporter",
    "register_store_route_task",
]
