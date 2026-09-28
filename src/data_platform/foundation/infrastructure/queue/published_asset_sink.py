"""Celery sink for F007 publication outbox. Does not import Layer 1 or Layer 2."""

from __future__ import annotations

from collections.abc import Mapping

from celery import Celery

from data_platform.foundation.infrastructure.queue.celery_app import LAYER2_INTAKE_QUEUE

LAYER1_ASSET_PUBLISHED = "layer1.asset.published"
LAYER2_INTAKE_TASK = "data_platform.layer2.intake"


class CeleryPublishedAssetSink:
    """Deliver only layer1.asset.published onto the Layer 2 intake queue by task name."""

    def __init__(self, app: Celery) -> None:
        self._app = app

    def deliver(self, event_type: str, payload: Mapping[str, object]) -> None:
        if event_type != LAYER1_ASSET_PUBLISHED:
            return
        envelope = {
            "schema_version": "1.0",
            "producer": "data-platform-api",
            "operation": "intake_published_asset",
            "tenant_id": payload["tenant_id"],
            "correlation_id": payload["correlation_id"],
            "published_at": payload["occurred_at"],
            "event": dict(payload),
        }
        self._app.send_task(
            LAYER2_INTAKE_TASK,
            args=[envelope],
            queue=LAYER2_INTAKE_QUEUE,
            ignore_result=True,
        )
