"""Structured-processing worker. Loads Layer 2 DB state; ignores extra task fields."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer2.application.use_cases.process_structured_run import ProcessStructuredRun
from data_platform.layer2.contracts.errors import Layer2Error
from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1
from data_platform.layer2.infrastructure.queue.structured_publisher import (
    STRUCTURED_PROCESSING_TASK,
)


class StructuredProcessingHandler:
    def __init__(self, use_case: ProcessStructuredRun) -> None:
        self._use_case = use_case

    def execute(self, message: Mapping[str, object]) -> dict[str, Any]:
        task = Layer2StructuredProcessingTaskV1.model_validate(message)
        result = self._use_case.execute(task.tenant_id, task.run_id)
        return {
            "run_id": str(result.run_id),
            "status": result.status,
            "step_status": result.step_status,
            "error_code": result.error_code,
            "batch_count": result.batch_count,
            "dataset_disposition": result.dataset_disposition,
        }


def register_structured_processing_task(
    app: Celery,
    handler: StructuredProcessingHandler,
    *,
    task_name: str = STRUCTURED_PROCESSING_TASK,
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
                    countdown=min(2 ** (attempt - 1), 8),
                    max_retries=max_attempts - 1,
                ) from error
            return {
                "status": "rejected",
                "error_code": error.code,
                "attempt": attempt,
                "batch_count": 0,
            }

    return run
