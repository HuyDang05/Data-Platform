"""Register the M02 worker task (no business HTTP endpoint is created)."""

from __future__ import annotations

from collections.abc import Mapping

from celery import Celery

from .tasks import (
    VECTOR_MATERIALIZATION_QUEUE,
    VECTOR_MATERIALIZATION_TASK,
    VectorArtifactMaterializer,
    VectorMaterializationTaskV1,
)


class RetryableMaterialization(Exception):
    """Raised for transient outcomes so Celery retries from the durable checkpoint."""


def register_vector_materialization_task(
    celery: Celery,
    materializer: VectorArtifactMaterializer,
    *,
    max_retries: int = 3,
    soft_time_limit: float = 30.0,
    hard_time_limit: float = 45.0,
) -> None:
    if not 1 <= max_retries <= 5 or not 0 < soft_time_limit < hard_time_limit <= 120:
        raise ValueError("invalid Layer 3 vector worker retry/deadline budget")

    @celery.task(  # type: ignore[untyped-decorator]
        name=VECTOR_MATERIALIZATION_TASK,
        queue=VECTOR_MATERIALIZATION_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(RetryableMaterialization,),
        retry_backoff=True,
        retry_kwargs={"max_retries": max_retries},
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
    )
    def materialize_vectors(raw_message: Mapping[str, object]) -> dict[str, object]:
        task = VectorMaterializationTaskV1.model_validate(raw_message)
        outcome = materializer.run(task)
        if outcome.status in {"RETRY", "PARTIAL"}:
            raise RetryableMaterialization(outcome.status)
        return outcome.as_dict()


__all__ = ["RetryableMaterialization", "register_vector_materialization_task"]
