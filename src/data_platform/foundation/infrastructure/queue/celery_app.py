"""Celery application shell and reference-only foundation publisher."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from celery import Celery

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

FOUNDATION_QUEUE = "foundation.smoke.v1"
SMOKE_TASK_NAME = "data_platform.foundation.smoke"


def create_celery_app(settings: EnvironmentConfiguration) -> Celery:
    """Create the foundation worker with safe serialization and finite transport waits."""
    broker_url = settings.broker_connection_url().get_secret_value()
    app = Celery("data-platform-foundation", broker=broker_url, backend=None)
    app.conf.update(
        accept_content=["json"],
        broker_connection_retry_on_startup=True,
        # A broker outage or refused reconnect must make the worker wait, not
        # exit after Celery's default 100 retries and silently strand its queue.
        broker_connection_retry=True,
        broker_connection_max_retries=None,
        broker_connection_timeout=settings.broker_connection_timeout_seconds,
        broker_pool_limit=1,
        broker_transport_options={
            "visibility_timeout": int(settings.broker_visibility_timeout_seconds),
            "socket_connect_timeout": settings.broker_connection_timeout_seconds,
            "socket_timeout": settings.broker_socket_timeout_seconds,
        },
        result_accept_content=["json"],
        result_backend=None,
        result_serializer="json",
        task_acks_late=True,
        task_default_queue=FOUNDATION_QUEUE,
        task_ignore_result=True,
        task_reject_on_worker_lost=True,
        task_routes={SMOKE_TASK_NAME: {"queue": FOUNDATION_QUEUE}},
        task_serializer="json",
        worker_cancel_long_running_tasks_on_connection_loss=True,
        worker_enable_remote_control=False,
        worker_prefetch_multiplier=1,
    )
    return app


class CeleryPublisher:
    """Adapter that publishes only validated foundation smoke messages."""

    def __init__(self, app: Celery) -> None:
        self._app = app

    def publish(self, message: Mapping[str, object], *, task_id: UUID) -> None:
        self._app.send_task(
            SMOKE_TASK_NAME,
            args=[dict(message)],
            task_id=str(task_id),
            queue=FOUNDATION_QUEUE,
            ignore_result=True,
        )
