from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from data_platform.layer3_storage.m02_vector_index.domain import (
    ArtifactKey,
    ArtifactState,
    IntegrityConflict,
    PageKey,
    PageReceipt,
    VectorArtifactVersion,
    reconcile_pages,
    resolve_replay,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    CHUNK_VERSIONS,
    DENSE_VECTORS,
    MEMBERSHIPS,
)
from tests.layer3_storage.support.vector_index_support import (
    FakeM04Client,
    all_pages,
    build_pipeline,
)

SHA = "a" * 64
KEY = PageKey("org-a", "m", 1, "CHUNK_SETS", "cs", 1, "cs:p1")


def _receipt(page: int = 1, root: str = SHA, key: PageKey = KEY) -> PageReceipt:
    return PageReceipt(key, page, SHA, 2, root, 2, 0, "r", SHA, SHA, datetime.now(UTC), "c")


@pytest.mark.unit
def test_replay_conflict_and_page_reconciliation_rules() -> None:
    assert resolve_replay(None, _receipt()) is None
    assert resolve_replay(_receipt(), _receipt()) is not None
    with pytest.raises(IntegrityConflict):
        resolve_replay(_receipt(), _receipt(root="b" * 64))
    artifact = VectorArtifactVersion(
        ArtifactKey("org-a", "cs", 1, SHA), "CHUNK_SETS", "L2-M07", 6, SHA, None
    )
    count, missing = reconcile_pages(artifact, (_receipt(1), _receipt(3)))
    assert (count, missing) == (4, (2,))
    with pytest.raises(IntegrityConflict):
        other = PageKey("org-a", "m", 1, "CHUNK_SETS", "cs", 1, "cs:other")
        reconcile_pages(artifact, (_receipt(1), _receipt(1, key=other)))
    with pytest.raises(IntegrityConflict):
        artifact.bind("b" * 64, SHA, 6, None)
    with pytest.raises(ValueError):
        VectorArtifactVersion(
            ArtifactKey("org-a", "x", 1, SHA), "SEMANTIC_ARTIFACTS", "L2-M06", 1, SHA, None
        )
    verified = artifact.verify(6, SHA)
    assert verified.state is ArtifactState.VERIFIED
    with pytest.raises(IntegrityConflict):
        verified.fail_integrity("x")


@pytest.mark.unit
def test_full_replay_is_idempotent_with_zero_duplicates() -> None:
    pipeline = build_pipeline()
    first = pipeline.materialize("manifest-1", 1)
    pipeline.m04.checkpoints.clear()
    second = pipeline.materialize("manifest-1", 1)
    assert all(item.status == "COMPLETED" for item in (*first, *second))
    assert all(item.pages_committed == 0 for item in second)
    with pipeline.sessions() as session:
        chunks = session.execute(select(func.count()).select_from(CHUNK_VERSIONS)).scalar_one()
        dense = session.execute(select(func.count()).select_from(DENSE_VECTORS)).scalar_one()
    assert chunks == len(pipeline.run.chunk_sets)
    assert dense == pipeline.run.dense["vector_count"]


@pytest.mark.unit
def test_crash_after_commit_before_ack_resumes_without_partial_current() -> None:
    from tests.layer3_storage.support.vector_index_support import synthetic_documents

    m04 = FakeM04Client(fail_ack_once_at=1)
    pipeline = build_pipeline(synthetic_documents(40), m04=m04)
    m04.fail_ack_once_at = None
    pipeline.materialize("manifest-1", 1, embeddings=False)
    m04.fail_ack_once_at = 1
    lexical = pipeline.tasks("manifest-1", 1)[-2]
    assert len(list(all_pages(pipeline, lexical))) >= 2
    with pytest.raises(RuntimeError):
        pipeline.vector.materializer.run(lexical)  # type: ignore[union-attr]
    with pipeline.sessions() as session:
        current = session.execute(
            select(func.count()).select_from(MEMBERSHIPS).where(MEMBERSHIPS.c.state == "CURRENT")
        ).scalar_one()
    assert current == 0
    resumed = pipeline.vector.materializer.run(lexical)  # type: ignore[union-attr]
    assert resumed.status == "COMPLETED" and resumed.pages_unchanged >= 1
    assert resumed.artifact_state == "VERIFIED"


@pytest.mark.unit
def test_conflicting_checksum_never_overwrites_prior_rows() -> None:
    pipeline = build_pipeline()
    task = pipeline.tasks("manifest-1", 1)[0]
    page = next(all_pages(pipeline, task))
    pipeline.vector.write.write(page)
    item = page.items[0]
    other = page.model_copy(
        update={
            "manifest_version": 2,
            "page_key": "other",
            "idempotency_key": "f" * 64,
            "items": (item.model_copy(update={"chunk_checksum": "e" * 64}),),
        }
    )
    result = pipeline.vector.write.write(other)
    assert result.status == "FAILED" and result.error.code == "L3-M02-INTEGRITY-CONFLICT"
    with pipeline.sessions() as session:
        stored = session.execute(select(CHUNK_VERSIONS.c.chunk_checksum)).scalar_one()
    assert stored == item.chunk_checksum
