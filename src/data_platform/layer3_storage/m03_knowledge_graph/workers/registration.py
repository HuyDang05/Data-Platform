"""Register the M03 worker without a business HTTP endpoint."""

from collections.abc import Mapping

from celery import Celery

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphMaterializationTaskV1,
)

from .tasks import (
    GRAPH_MATERIALIZATION_QUEUE,
    GRAPH_MATERIALIZATION_TASK,
    GraphArtifactMaterializer,
)


class RetryableGraphMaterialization(Exception):
    pass


def register_graph_materialization_task(
    celery: Celery,
    materializer: GraphArtifactMaterializer,
    *,
    max_retries: int = 3,
    soft_time_limit: float = 30.0,
    hard_time_limit: float = 45.0,
) -> None:
    if not 1 <= max_retries <= 5 or not 0 < soft_time_limit < hard_time_limit <= 120:
        raise ValueError("invalid Layer 3 graph worker retry/deadline budget")

    @celery.task(  # type: ignore[untyped-decorator]
        name=GRAPH_MATERIALIZATION_TASK,
        queue=GRAPH_MATERIALIZATION_QUEUE,
        acks_late=True,
        ignore_result=True,
        autoretry_for=(RetryableGraphMaterialization,),
        retry_backoff=True,
        retry_kwargs={"max_retries": max_retries},
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
    )
    def materialize_graph(raw_message: Mapping[str, object]) -> dict[str, object]:
        task = GraphMaterializationTaskV1.model_validate(raw_message)
        outcome = materializer.run(task)
        if outcome.status in {"RETRY", "PARTIAL"}:
            raise RetryableGraphMaterialization(outcome.status)
        return outcome.as_dict()


__all__ = ["RetryableGraphMaterialization", "register_graph_materialization_task"]
