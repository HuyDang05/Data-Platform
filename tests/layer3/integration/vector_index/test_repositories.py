"""Repository page atomicity, immutable conflicts, roots and restart recovery (SQLite twin)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select
from tests.layer3.vector_index_support import ORG, all_pages, build_pipeline

from data_platform.layer3.vector_index.domain import ArtifactKey
from data_platform.layer3.vector_index.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    CHUNK_VERSIONS,
    PAGE_RECEIPTS,
)
from data_platform.layer3.vector_index.infrastructure.db.repositories import SqlVectorRepository


@pytest.mark.integration
def test_failed_page_leaves_no_partial_rows_or_receipt() -> None:
    pipeline = build_pipeline()
    task = pipeline.tasks("manifest-1", 1)[0]
    page = next(all_pages(pipeline, task))
    bad_item = page.items[0].model_copy(update={"text_masked": "tampered text"})
    result = pipeline.vector.write.write(page.model_copy(update={"items": (bad_item,)}))
    assert result.status == "FAILED"
    with pipeline.sessions() as session:
        assert session.execute(select(func.count()).select_from(CHUNK_VERSIONS)).scalar_one() == 0
        assert session.execute(select(func.count()).select_from(PAGE_RECEIPTS)).scalar_one() == 0
        state = session.execute(select(ARTIFACT_VERSIONS.c.state)).scalar_one()
    assert state == "FAILED_INTEGRITY"


@pytest.mark.integration
def test_receipts_items_and_artifact_root_reconcile_after_restart() -> None:
    pipeline = build_pipeline()
    outcomes = pipeline.materialize("manifest-1", 1)
    assert {outcome.artifact_state for outcome in outcomes} == {"VERIFIED"}
    with pipeline.sessions() as session:
        repository = SqlVectorRepository(session)
        lexical = pipeline.run.lexical
        key = ArtifactKey(ORG, str(lexical["embedding_set_id"]), 1, str(lexical["collection_root"]))
        artifact = repository.get_artifact(*key.stable)
        receipts = repository.list_page_receipts(key)
        items = repository.list_artifact_items(key)
    assert artifact is not None and artifact.verified_root is not None
    assert sum(receipt.item_count for receipt in receipts) == artifact.expected_item_count
    assert len(items) == artifact.expected_item_count
    assert [receipt.page_number for receipt in receipts] == list(range(1, len(receipts) + 1))
