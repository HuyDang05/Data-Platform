"""Celery sink that claims F008 pending commands and publishes reference-only tasks."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.contracts.errors import Layer2Error

LAYER2_DISPATCH_OUTBOX_TASK = "data_platform.layer2.dispatch_outbox"


class DispatchLayer2OutboxHandler:
    def __init__(self, use_case: DispatchLayer2Outbox) -> None:
        self._use_case = use_case

    def execute(self, message: Mapping[str, object]) -> dict[str, Any]:
        tenant_id = str(message["tenant_id"])
        run_id = UUID(str(message["run_id"]))
        result = self._use_case.execute(tenant_id, run_id)
        return {
            "command_id": None if result.command_id is None else str(result.command_id),
            "state": result.state,
            "published": result.published,
        }


def register_dispatch_outbox_task(
    app: Celery,
    handler: DispatchLayer2OutboxHandler,
    *,
    task_name: str = LAYER2_DISPATCH_OUTBOX_TASK,
    max_attempts: int = 2,
    soft_time_limit: float,
    hard_time_limit: float,
) -> Task:
    @app.task(  # type: ignore[untyped-decorator]
        bind=True,
        name=task_name,
        acks_late=True,
        reject_on_worker_lost=True,
        ignore_result=True,
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
        max_retries=max_attempts - 1,
    )
    def run(task: Task, message: Mapping[str, object]) -> dict[str, object]:
        attempt = int(getattr(task.request, "retries", 0) or 0) + 1
        try:
            outcome = handler.execute(message)
            outcome["attempt"] = attempt
            return outcome
        except ValidationError:
            return {"status": "rejected", "error_code": "L2_CONTRACT_INVALID", "attempt": attempt}
        except Layer2Error as error:
            if error.retryable:
                raise task.retry(
                    countdown=min(2 ** (attempt - 1), 8), max_retries=max_attempts - 1
                ) from error
            return {"status": "rejected", "error_code": error.code, "attempt": attempt}

    return run
