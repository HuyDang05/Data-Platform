"""Celery sink for public published-asset intake. Does not run extractors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error
from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1

LAYER2_INTAKE_TASK = "data_platform.layer2.intake"


class IntakePublishedAssetHandler:
    def __init__(self, use_case: IngestPublishedAsset) -> None:
        self._use_case = use_case

    def execute(self, message: Mapping[str, object]) -> dict[str, Any]:
        task = Layer2IntakeTaskV1.model_validate(message)
        result = self._use_case.execute(task.event)
        return {
            "status": result.status.value,
            "run_id": str(result.run_id),
            "correlation_id": str(result.correlation_id),
            "attempt": 1,
            "effective_result": result.created or result.status.value == "QUEUED",
        }


def register_intake_task(
    app: Celery,
    handler: IntakePublishedAssetHandler,
    *,
    task_name: str = LAYER2_INTAKE_TASK,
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
        del task
        try:
            return handler.execute(message)
        except ValidationError:
            return {"status": "rejected", "error_code": "L2_CONTRACT_INVALID"}
        except Layer2Error as error:
            if error.retryable:
                raise
            return {
                "status": "rejected",
                "error_code": error.code,
                "run_id": None,
                "attempt": 1,
                "effective_result": False,
            }

    return run
