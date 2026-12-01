"""Idempotent bounded Layer 3 materialization worker registration (M01 curated + M02 vector)."""

from collections.abc import Mapping

from celery import Celery

from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1
from data_platform.layer3_storage.m02_vector_index.workers import (
    VECTOR_MATERIALIZATION_QUEUE,
    VECTOR_MATERIALIZATION_TASK,
    VECTOR_TASK_PAYLOAD,
    register_vector_materialization_task,
)
from data_platform.layer3_storage.m03_knowledge_graph.workers import (
    GRAPH_MATERIALIZATION_QUEUE,
    GRAPH_MATERIALIZATION_TASK,
    GRAPH_TASK_PAYLOAD,
    register_graph_materialization_task,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    INTAKE_TASK as METADATA_INTAKE_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    LIFECYCLE_TASK as METADATA_LIFECYCLE_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    MATERIALIZE_TASK as METADATA_COORDINATION_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    OUTBOX_TASK as METADATA_OUTBOX_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    PUBLISH_HEADS_TASK as METADATA_PUBLISH_HEADS_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    RECONCILE_TASK as METADATA_RECONCILE_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    RESYNC_PROCESS_TASK as METADATA_RESYNC_PROCESS_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    RESYNC_TASK as METADATA_RESYNC_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    ROUTE_RESULT_TASK as METADATA_ROUTE_RESULT_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    SYNC_TASK as METADATA_SYNC_TASK,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers.tasks import (
    register_metadata_lineage_tasks,
)
from data_platform.layer3_storage.wiring.materialization import MaterializationRouter
from data_platform.layer3_storage.wiring.workers.routes import ROUTE_TASK_PAYLOAD, STORE_ROUTE_TASKS

MATERIALIZATION_TASK = "layer3.materialization.v1"
MATERIALIZATION_QUEUE = "layer3.materialization.v1"

#: Worker name → accepted payload contract, for every Layer 3 task.
LAYER3_TASK_PAYLOADS: dict[str, str] = {
    MATERIALIZATION_TASK: "data-platform.l3.m01.curated-write.v1",
    VECTOR_MATERIALIZATION_TASK: VECTOR_TASK_PAYLOAD,
    GRAPH_MATERIALIZATION_TASK: GRAPH_TASK_PAYLOAD,
    METADATA_INTAKE_TASK: "data-platform.l3.m04.manifest-intake.v1",
    METADATA_RECONCILE_TASK: "data-platform.l3.m04.reconciliation-command.v1",
    METADATA_COORDINATION_TASK: "data-platform.l3.m04.materialization-route.v1",
    METADATA_LIFECYCLE_TASK: "data-platform.l3.m04.lifecycle-command.v1",
    METADATA_OUTBOX_TASK: "data-platform.l3.m04.outbox-dispatch.v1",
    METADATA_RESYNC_TASK: "data-platform.l3.m04.resync-command.v1",
    METADATA_ROUTE_RESULT_TASK: "data-platform.l3.m04.route-result.v1",
    METADATA_SYNC_TASK: "data-platform.l3.m04.manifest-sync.v1",
    METADATA_RESYNC_PROCESS_TASK: "data-platform.l3.m04.resync-process.v1",
    METADATA_PUBLISH_HEADS_TASK: "data-platform.l3.m04.publish-heads.v1",
    **{task.task_name: ROUTE_TASK_PAYLOAD for task in STORE_ROUTE_TASKS.values()},
}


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
    "GRAPH_MATERIALIZATION_QUEUE",
    "GRAPH_MATERIALIZATION_TASK",
    "LAYER3_TASK_PAYLOADS",
    "MATERIALIZATION_QUEUE",
    "MATERIALIZATION_TASK",
    "METADATA_COORDINATION_TASK",
    "METADATA_INTAKE_TASK",
    "METADATA_LIFECYCLE_TASK",
    "METADATA_OUTBOX_TASK",
    "METADATA_RECONCILE_TASK",
    "METADATA_RESYNC_TASK",
    "METADATA_ROUTE_RESULT_TASK",
    "VECTOR_MATERIALIZATION_QUEUE",
    "VECTOR_MATERIALIZATION_TASK",
    "register_graph_materialization_task",
    "register_layer3_materialization_task",
    "register_metadata_lineage_tasks",
    "register_vector_materialization_task",
]
