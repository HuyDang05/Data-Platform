"""M01 step command -> M07 over the real M04 chunking view and the real M06 public reader."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid5

import pytest

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries.read_chunking_input_v2 import (
    ReadChunkingInput,
)
from data_platform.layer2_processing.m07_chunking_embedding.composition import (
    build_chunking_embedding_runtime,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.store import (
    InMemoryM07StoreUnitOfWorkFactory,
)
from data_platform.layer2_processing.wiring.executors import ChunkingEmbeddingStepExecutor
from tests.layer2_processing.m06_semantic_enrichment.unit.test_rule_only_step import (
    ORG,
    _command,
    _World,
)
from tests.layer2_processing.m06_semantic_enrichment.unit.test_rule_only_step import (
    world as m06_world,  # noqa: F401 - shared M06 world fixture
)


def _m04_view(world: _World) -> ReadChunkingInput:
    class _Uow:
        def __enter__(self) -> Any:
            return SimpleNamespace(store=SimpleNamespace(read_page=world.m04.read))

        def __exit__(self, *args: object) -> None:
            return None

    return ReadChunkingInput(_Uow)


def _m07_command(world: _World, semantic_status: Any, effect: str) -> ProcessingStepCommandV1:
    base = _command("document", world.inputs["document"], effect)
    normalization = world.inputs["document"][0]
    return base.model_copy(
        update={
            "target_module": "L2-M07",
            "operation": "CHUNK_AND_EMBED",
            "command_id": uuid5(UUID(int=21), effect),
            "input_artifacts": (normalization, semantic_status.output_artifacts[0]),
        }
    )


@pytest.mark.unit
def test_m01_command_runs_m07_over_accepted_m06_context(m06_world: _World) -> None:  # noqa: F811
    world = m06_world
    semantic_status = world.run("document")
    assert semantic_status.state == "SUCCEEDED"
    uow = InMemoryM07StoreUnitOfWorkFactory()
    runtime = build_chunking_embedding_runtime(
        uow_factory=uow,
        read_chunking_page=_m04_view(world),
        semantic_reader=world.semantic.reader,
    )
    beats: list[str] = []
    executor = ChunkingEmbeddingStepExecutor(
        runtime, heartbeat=lambda _: beats.append("beat"), heartbeat_interval_seconds=0
    )

    status = executor(_m07_command(world, semantic_status, "m07-first"))

    assert status.state == "SUCCEEDED" and status.producer_module == "L2-M07"
    (output,) = status.output_artifacts
    assert output.artifact_kind == "CHUNK_SET"
    assert beats
    (row,) = uow.store.list_prefixed("chunks", ORG, "").values()
    text = row["text"]
    # Accepted M06 results become context; review-required topic/claim do not.
    assert "Loại tài liệu: Ghi chú hồ sơ xử lý" in text
    assert "Chính sách liên quan: QH-RET-2026-v1" in text
    assert "khách hàng: 1 (đã liên kết)" in text
    assert "Đổi cỡ sản phẩm" not in text
    assert "Hồ sơ chưa đủ cơ sở để đóng" not in text  # the claim is review-required
    # The source lines are all there, in order, with their line numbers.
    assert [line["line_number"] for line in row["lines"]] == [1, 2, 3, 4]
    assert "QH-RET-2026-v1. Điều này chưa đủ cơ sở để đóng hồ sơ." in text
    # Re-delivery of the same M01 command is idempotent.
    again = executor(_m07_command(world, semantic_status, "m07-first"))
    assert again.output_artifacts == status.output_artifacts
    built = runtime.build_embedding_sets(ORG)
    assert built["lexical"]["vector_count"] == 1


def test_heartbeats_are_sent_at_most_once_per_interval() -> None:
    class _Runtime:
        def execute(self) -> None: ...
        def pinned_inputs(self) -> None: ...

    clock = [0.0]
    sent: list[object] = []
    executor = ChunkingEmbeddingStepExecutor(
        _Runtime(),
        heartbeat=sent.append,
        heartbeat_interval_seconds=60,
        monotonic=lambda: clock[0],
    )
    command = object()
    beat = executor._throttled_heartbeat(command)  # type: ignore[arg-type]
    assert beat is not None
    for now in (1.0, 30.0, 59.0):  # a fast step never renews the lease
        clock[0] = now
        beat()
    assert sent == []
    clock[0] = 61.0
    beat()
    clock[0] = 100.0
    beat()
    clock[0] = 125.0
    beat()
    assert sent == [command, command]
    assert ChunkingEmbeddingStepExecutor(_Runtime())._throttled_heartbeat(command) is None  # type: ignore[arg-type]
