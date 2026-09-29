"""Celery sink for public published-asset intake. Does not run extractors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error
from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1
from data_platform.layer2.domain.run_states import ProcessingRunStatus

LAYER2_INTAKE_TASK = "data_platform.layer2.intake"


class IntakePublishedAssetHandler:
    def __init__(
        self,
        use_case: IngestPublishedAsset,
        *,
        dispatcher: DispatchLayer2Outbox | None = None,
        max_attempts: int = 2,
    ) -> None:
        self._use_case = use_case
        self._dispatcher = dispatcher
        self._max_attempts = max_attempts

    def execute(self, message: Mapping[str, object], *, attempt: int = 1) -> dict[str, Any]:
        task = Layer2IntakeTaskV1.model_validate(message)
        result = self._use_case.execute(task.event)
        if self._dispatcher is not None and result.status is ProcessingRunStatus.QUEUED:
            self._dispatcher.execute(task.tenant_id, result.run_id)
        return {
            "status": result.status.value,
            "run_id": str(result.run_id),
            "correlation_id": str(result.correlation_id),
            "attempt": attempt,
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
        attempt = int(getattr(task.request, "retries", 0) or 0) + 1
        try:
            outcome = handler.execute(message, attempt=attempt)
            outcome["attempt"] = attempt
            return outcome
        except ValidationError:
            return {"status": "rejected", "error_code": "L2_CONTRACT_INVALID", "attempt": attempt}
        except Layer2Error as error:
            if error.retryable:
                countdown = min(2 ** (attempt - 1), 8)
                raise task.retry(countdown=countdown, max_retries=max_attempts - 1) from error
            status = "dead_letter" if error.code == "L2_PLAN_READ_UNAVAILABLE" else "rejected"
            return {
                "status": status,
                "error_code": error.code,
                "run_id": None,
                "attempt": attempt,
                "effective_result": False,
            }

    return run
