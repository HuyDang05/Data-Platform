"""Idempotent bounded Layer 3 materialization worker registration."""

from collections.abc import Mapping

from celery import Celery

from data_platform.layer3.curated_store.public.v1 import CuratedWriteRequestV1
from data_platform.layer3.materialization import MaterializationRouter

MATERIALIZATION_TASK = "layer3.materialization.v1"
MATERIALIZATION_QUEUE = "layer3.materialization.v1"


def register_layer3_materialization_task(
    celery: Celery,
    router: MaterializationRouter,
    *,
    max_retries: int = 3,
    soft_time_limit: float = 30.0,
    hard_time_limit: float = 45.0,
) -> None:
    if not 1 <= max_retries <= 5 or not 0 < soft_time_limit < hard_time_limit <= 120:
        raise ValueError("invalid Layer 3 worker retry/deadline budget")

    @celery.task(  # type: ignore[untyped-decorator]
        name=MATERIALIZATION_TASK,
        queue=MATERIALIZATION_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": max_retries},
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
    )
    def materialize(raw_message: Mapping[str, object]) -> dict[str, object]:
        request = CuratedWriteRequestV1.model_validate(raw_message)
        result = router.materialize(request)
        return {
            "status": result.status,
            "manifest_id": result.manifest_id,
            "artifact_id": result.artifact_id,
            "page_key": result.page_key,
            "accepted_count": result.accepted_count,
            "item_root": result.item_root,
        }


__all__ = [
    "MATERIALIZATION_QUEUE",
    "MATERIALIZATION_TASK",
    "register_layer3_materialization_task",
]
