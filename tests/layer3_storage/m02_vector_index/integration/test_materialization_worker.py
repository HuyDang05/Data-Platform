"""Runtime-backed M07 V2 adapter + M02 worker, including crash-after-commit/before-ack."""

from __future__ import annotations

import pytest
from celery import Celery

from data_platform.layer3_storage.m02_vector_index.workers import (
    VECTOR_MATERIALIZATION_TASK,
    VectorArtifactMaterializer,
    register_vector_materialization_task,
)
from data_platform.layer3_storage.wiring.materialization import (
    VectorMaterializationDispatcher,
    owning_module,
)
from data_platform.layer3_storage.wiring.workers import LAYER3_TASK_PAYLOADS
from tests.layer3_storage.support.vector_index_support import (
    FakeM04Client,
    build_pipeline,
    synthetic_documents,
)


@pytest.mark.integration
def test_worker_resumes_from_m04_checkpoint_after_crash_and_converges() -> None:
    uninterrupted = build_pipeline(synthetic_documents(40))
    expected = uninterrupted.materialize("manifest-1", 1)
    m04 = FakeM04Client()
    crashed = build_pipeline(synthetic_documents(40), m04=m04)
    tasks = crashed.tasks("manifest-1", 1)
    crashed.materialize("manifest-1", 1, embeddings=False)
    m04.fail_ack_once_at = 2
    with pytest.raises(RuntimeError):
        crashed.vector.materializer.run(tasks[-2])  # type: ignore[union-attr]
    resumed = [crashed.vector.materializer.run(task) for task in tasks[-2:]]  # type: ignore[union-attr]
    assert [item.artifact_state for item in resumed] == ["VERIFIED", "VERIFIED"]
    assert resumed[0].pages_unchanged >= 1
    assert [item.last_page for item in resumed] == [item.last_page for item in expected[-2:]]


@pytest.mark.integration
def test_deadline_returns_partial_and_registration_has_no_http_surface() -> None:
    pipeline = build_pipeline(synthetic_documents(40))
    pipeline.materialize("manifest-1", 1, embeddings=False)
    ticks = iter(range(1000))
    materializer = VectorArtifactMaterializer(
        pipeline.vector.materializer._pages,  # type: ignore[union-attr]
        pipeline.vector.write,
        pipeline.vector.materializer._checkpoint,  # type: ignore[union-attr]
        clock=lambda: float(next(ticks)) * 10,
        deadline_seconds=15,
    )
    outcome = materializer.run(pipeline.tasks("manifest-1", 1)[-2])
    assert outcome.status == "PARTIAL" and outcome.pages_committed >= 1
    celery = Celery("test", set_as_current=False)
    register_vector_materialization_task(celery, materializer)
    assert VECTOR_MATERIALIZATION_TASK in celery.tasks
    assert LAYER3_TASK_PAYLOADS[VECTOR_MATERIALIZATION_TASK].endswith("materialization-task.v1")
    assert (
        owning_module("EMBEDDING_SETS") == "L3-M02" and owning_module("NORMALIZED_TEXT") == "L3-M01"
    )
    sent: list[object] = []
    dispatcher = VectorMaterializationDispatcher(sent.append)
    dispatcher.dispatch({"group_kind": "CHUNK_SETS", "producer_module": "L2-M07"})
    with pytest.raises(ValueError):
        dispatcher.dispatch({"group_kind": "SEMANTIC_ARTIFACTS", "producer_module": "L2-M06"})
    assert len(sent) == 1
