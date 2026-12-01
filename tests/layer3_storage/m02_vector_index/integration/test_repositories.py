"""Repository page atomicity, immutable conflicts, roots and restart recovery (SQLite twin)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import func, select

from data_platform.layer3_storage.m02_vector_index.domain import ArtifactKey
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    CHUNK_VERSIONS,
    MANIFEST_BINDINGS,
    PAGE_RECEIPTS,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.repositories import (
    SqlVectorRepository,
)
from tests.layer3_storage.support.vector_index_support import ORG, all_pages, build_pipeline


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


@pytest.mark.integration
def test_a_concurrent_insert_race_is_retryable_and_never_poisons_the_artifact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pipeline = build_pipeline()
    task = pipeline.tasks("manifest-1", 1)[0]
    page = next(all_pages(pipeline, task))
    original = SqlVectorRepository._existing
    raced = {"done": False}

    def missed_once(self: Any, table: Any, key_columns: Any, org: Any, keys: Any) -> Any:
        found = original(self, table, key_columns, org, keys)
        if table is MANIFEST_BINDINGS and not raced["done"]:
            raced["done"] = True
            # another worker inserts the shared manifest binding between our check and insert
            with pipeline.sessions() as other:
                other.execute(
                    MANIFEST_BINDINGS.insert().values(
                        organization_id=ORG, scope_key=page.scope_key,
                        manifest_id=page.manifest_id, manifest_version=page.manifest_version,
                        manifest_checksum=page.manifest_checksum,
                        registered_at=datetime.now(UTC), correlation_id="other",
                    )
                )  # fmt: skip
                other.commit()
        return found

    monkeypatch.setattr(SqlVectorRepository, "_existing", missed_once)
    first = pipeline.vector.write.write(page)
    assert first.status == "FAILED" and first.error is not None
    assert first.error.retryable  # a race, not an integrity conflict
    with pipeline.sessions() as session:
        states = set(session.execute(select(ARTIFACT_VERSIONS.c.state)).scalars())
    assert "FAILED_INTEGRITY" not in states
    assert pipeline.vector.write.write(page).status in {"COMMITTED", "INSERTED"}
