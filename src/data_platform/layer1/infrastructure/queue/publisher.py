"""Reference-only Layer 1 Celery operation publisher."""

from __future__ import annotations

from celery import Celery

from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.shared.kernel.clock import Clock

OPERATION_TASK_NAME = "data_platform.layer1.operation"


class CeleryOperationPublisher:
    def __init__(self, app: Celery, clock: Clock) -> None:
        self._app = app
        self._clock = clock

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        run = publication.run
        message = Layer1OperationTaskV1(
            schema_version="1.0",
            producer="data-platform-api",
            operation=run.operation_type.value,
            run_id=run.id,
            source_id=run.source_id,
            configuration_version=run.configuration_version,
            scope_version=run.scope_version,
            environment_id=publication.environment_id,
            tenant_id=run.tenant_id,
            correlation_id=run.correlation_id,
            idempotency_key=publication.idempotency_key,
            request_checksum=run.request_fingerprint,
            published_at=self._clock.now(),
            deadline_at=run.deadline_at,
        )
        try:
            self._app.send_task(
                OPERATION_TASK_NAME,
                args=[message.model_dump(mode="json")],
                task_id=str(run.id),
                ignore_result=True,
                retry=False,
            )
        except Exception:
            return DispatchOutcome(confirmed=False, attempts=1)
        return DispatchOutcome(confirmed=True, attempts=1)
