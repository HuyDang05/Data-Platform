"""Celery publisher for Layer 2 structured-processing tasks."""

from __future__ import annotations

from celery import Celery

from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1

STRUCTURED_PROCESSING_TASK = "data_platform.layer2.structured_processing"
LAYER2_STRUCTURED_QUEUE = "layer2.structured.v1"


class CeleryStructuredProcessingPublisher:
    def __init__(self, app: Celery) -> None:
        self._app = app

    def publish(self, task: Layer2StructuredProcessingTaskV1) -> None:
        self._app.send_task(
            STRUCTURED_PROCESSING_TASK,
            args=[task.model_dump(mode="json")],
            task_id=str(task.command_id),
            queue=LAYER2_STRUCTURED_QUEUE,
            ignore_result=True,
        )
