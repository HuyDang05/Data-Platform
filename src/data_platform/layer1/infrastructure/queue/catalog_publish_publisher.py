"""Celery publisher for CatalogPublicationTaskV7 on the shared Layer 1 queue."""

from __future__ import annotations

from uuid import UUID

from celery import Celery

from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.infrastructure.queue.publisher import OPERATION_TASK_NAME


class CeleryCatalogPublishPublisher:
    def __init__(self, app: Celery) -> None:
        self._app = app

    def publish(self, message: CatalogPublicationTaskV7) -> DispatchOutcome:
        try:
            self._app.send_task(
                OPERATION_TASK_NAME,
                args=[message.model_dump(mode="json")],
                task_id=str(message.publication_id),
                ignore_result=True,
                retry=False,
            )
        except Exception:
            return DispatchOutcome(confirmed=False, attempts=1)
        return DispatchOutcome(confirmed=True, attempts=1)

    def publish_id(self, publication_id: UUID) -> str:
        return str(publication_id)
