from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import TypeVar

from celery import Celery

from ..composition import MetadataLineageComposition
from ..public.v1.intake import ManifestIntakeRequestV1
from ..public.v1.resync import ResyncCommandV1

INTAKE_TASK = "layer3.m04.manifest-intake.v1"
RECONCILE_TASK = "layer3.m04.reconcile.v1"
MATERIALIZE_TASK = "layer3.m04.materialize.v1"
LIFECYCLE_TASK = "layer3.m04.lifecycle.v1"
OUTBOX_TASK = "layer3.m04.outbox.v1"
RESYNC_TASK = "layer3.m04.resync.v1"
M04_QUEUE = "layer3.m04.v1"
ResultT = TypeVar("ResultT")


def register_metadata_lineage_tasks(
    celery: Celery,
    composition: MetadataLineageComposition,
    *,
    reconcile: Callable[[Mapping[str, object]], object] | None = None,
    materialize: Callable[[Mapping[str, object]], object] | None = None,
    lifecycle: Callable[[Mapping[str, object]], object] | None = None,
    publish_outbox: Callable[[], object] | None = None,
) -> None:
    if (
        composition.status != "AVAILABLE"
        or composition.register_manifest is None
        or composition.claim_job is None
        or composition.resync_manifest is None
    ):
        raise ValueError("available L3-M04 composition is required")
    register_manifest = composition.register_manifest
    claim_job = composition.claim_job
    resync_manifest = composition.resync_manifest

    def durable(action: Callable[[], ResultT]) -> ResultT:
        try:
            result = action()
            composition.commit()
            return result
        except Exception:
            composition.rollback()
            raise

    @celery.task(  # type: ignore[untyped-decorator]
        name=INTAKE_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def intake(raw: Mapping[str, object]) -> dict[str, object]:
        request = ManifestIntakeRequestV1.model_validate(raw)
        result = durable(lambda: register_manifest.execute(request))
        return result.model_dump(mode="json")

    @celery.task(  # type: ignore[untyped-decorator]
        name=RECONCILE_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def reconcile_task(raw: Mapping[str, object]) -> object:
        if reconcile is None:
            raise RuntimeError("L3_M04_RECONCILER_NOT_CONFIGURED")
        return durable(lambda: reconcile(raw))

    @celery.task(  # type: ignore[untyped-decorator]
        name=MATERIALIZE_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def materialize_task(raw: Mapping[str, object]) -> object:
        if materialize is not None:
            return durable(lambda: materialize(raw))
        claim = durable(
            lambda: claim_job.execute(
                "m04-worker", datetime.now(UTC), timedelta(seconds=30)
            )
        )
        return (
            None
            if claim is None
            else {"job_id": claim[0].job_id, "fence": claim[1].fence}
        )

    @celery.task(  # type: ignore[untyped-decorator]
        name=LIFECYCLE_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def lifecycle_task(raw: Mapping[str, object]) -> object:
        if lifecycle is None:
            raise RuntimeError("L3_M04_LIFECYCLE_HANDLER_NOT_CONFIGURED")
        return durable(lambda: lifecycle(raw))

    @celery.task(  # type: ignore[untyped-decorator]
        name=OUTBOX_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def outbox_task() -> object:
        if publish_outbox is None:
            raise RuntimeError("L3_M04_OUTBOX_NOT_CONFIGURED")
        return durable(publish_outbox)

    @celery.task(  # type: ignore[untyped-decorator]
        name=RESYNC_TASK,
        queue=M04_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 5},
        soft_time_limit=30,
        time_limit=45,
    )
    def resync_task(raw: Mapping[str, object]) -> dict[str, object]:
        command = ResyncCommandV1.model_validate(raw)
        result = durable(lambda: resync_manifest.execute(command))
        return result.model_dump(mode="json")


__all__ = [
    "INTAKE_TASK",
    "LIFECYCLE_TASK",
    "M04_QUEUE",
    "MATERIALIZE_TASK",
    "OUTBOX_TASK",
    "RECONCILE_TASK",
    "RESYNC_TASK",
    "register_metadata_lineage_tasks",
]
