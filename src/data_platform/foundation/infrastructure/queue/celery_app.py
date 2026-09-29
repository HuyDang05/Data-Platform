"""Celery application shell and reference-only publisher adapter."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from celery import Celery

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

FOUNDATION_QUEUE = "foundation.smoke.v1"
LAYER1_OPERATION_QUEUE = "layer1.operations.v1"
LAYER2_INTAKE_QUEUE = "layer2.intake.v1"
LAYER2_STRUCTURED_QUEUE = "layer2.structured.v1"


def create_celery_app(settings: EnvironmentConfiguration) -> Celery:
    """Create the single worker application with safe serialization and finite transport waits."""
    app = Celery("data-platform-foundation", broker=settings.broker_url, backend=None)
    transport_timeout = min(0.5, settings.publish_timeout_seconds / 3)
    app.conf.update(
        accept_content=["json"],
        broker_connection_retry_on_startup=True,
        broker_connection_timeout=transport_timeout,
        broker_transport_options={
            "visibility_timeout": int(settings.broker_visibility_timeout_seconds),
            "socket_connect_timeout": transport_timeout,
            "socket_timeout": transport_timeout,
        },
        result_accept_content=["json"],
        result_backend=None,
        result_serializer="json",
        task_acks_late=True,
        task_default_queue=FOUNDATION_QUEUE,
        task_ignore_result=True,
        task_reject_on_worker_lost=True,
        task_routes={
            "data_platform.layer1.operation": {"queue": LAYER1_OPERATION_QUEUE},
            "data_platform.layer2.intake": {"queue": LAYER2_INTAKE_QUEUE},
            "data_platform.layer2.structured_processing": {"queue": LAYER2_STRUCTURED_QUEUE},
            "data_platform.layer2.dispatch_outbox": {"queue": LAYER2_STRUCTURED_QUEUE},
        },
        task_serializer="json",
        worker_cancel_long_running_tasks_on_connection_loss=True,
        worker_prefetch_multiplier=1,
    )
    return app


class CeleryPublisher:
    """Adapter that publishes only validated reference messages."""

    def __init__(self, app: Celery) -> None:
        self._app = app

    def publish(self, message: Mapping[str, object], *, task_id: UUID) -> None:
        self._app.send_task(
            "data_platform.foundation.smoke",
            args=[dict(message)],
            task_id=str(task_id),
            queue=FOUNDATION_QUEUE,
            ignore_result=True,
        )
