"""VectorWritePortV1: replay, conflict, page root, counts and structured errors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m02_vector_index.public.v1 import VectorWriteRequestV1
from tests.layer3_storage.support.vector_index_support import Pipeline, all_pages, build_pipeline

EXAMPLES = Path("specs/l3-m02-vector-index/contracts/examples/vector-write-v1.json")


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    return build_pipeline()


@pytest.mark.contract
def test_exact_replay_returns_prior_effect_and_deterministic_root(pipeline: Pipeline) -> None:
    task = pipeline.tasks("manifest-w", 1)[0]
    page = next(all_pages(pipeline, task))
    first = pipeline.vector.write.write(page)
    replay = pipeline.vector.write.write(page)
    assert first.status == "COMMITTED" and first.inserted_count == len(page.items)
    assert replay.status == "UNCHANGED" and replay.unchanged_count == len(page.items)
    assert replay.item_root == first.item_root and replay.committed_at == first.committed_at
    assert first.accepted_count == first.inserted_count + first.unchanged_count
    assert next(all_pages(pipeline, task)).page_checksum == page.page_checksum


@pytest.mark.contract
def test_same_page_key_with_other_content_is_a_structured_conflict(pipeline: Pipeline) -> None:
    task = pipeline.tasks("manifest-w", 1)[0]
    page = next(all_pages(pipeline, task))
    pipeline.vector.write.write(page)
    tampered = page.model_copy(update={"page_checksum": "f" * 64})
    result = pipeline.vector.write.write(tampered)
    assert result.status == "FAILED"
    assert result.error is not None and result.error.code == "L3-M02-INTEGRITY-CONFLICT"
    assert result.error.retryable is False and result.rejected_count == len(page.items)
    assert "Khách" not in result.error.safe_message


@pytest.mark.contract
def test_request_counts_groups_and_bounds_are_strict() -> None:
    example = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    chunk_page = example["chunk_page"]
    with pytest.raises(ValidationError):
        VectorWriteRequestV1.model_validate({**chunk_page, "expected_item_count": 2})
    with pytest.raises(ValidationError):
        VectorWriteRequestV1.model_validate({**chunk_page, "profile_root": "a" * 64})
    with pytest.raises(ValidationError):
        VectorWriteRequestV1.model_validate({**chunk_page, "producer_module": "L2-M06"})
    with pytest.raises(ValidationError):
        VectorWriteRequestV1.model_validate({**chunk_page, "group_kind": "SEMANTIC_ARTIFACTS"})
    dense_page = example["dense_page"]
    with pytest.raises(ValidationError):
        VectorWriteRequestV1.model_validate(
            {**dense_page, "items": [{**dense_page["items"][1], "values": [0.0] * 1023}]}
        )
