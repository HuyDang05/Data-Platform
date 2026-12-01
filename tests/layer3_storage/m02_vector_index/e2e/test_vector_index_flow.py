"""L3-CP04 local candidate scenarios on a synthetic 391-chunk corpus (SQLite twin).

These prove the composed M07 V2 → M02 → visibility → search flow. They are NOT CP04 evidence on
their own: the locked real corpus, real PostgreSQL/pgvector and L3-M04 are still required.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import Table, func, select

from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    dense_collection_root,
    lexical_collection_root,
)
from data_platform.layer3_storage.m02_vector_index.domain import ArtifactKey
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    CHUNK_VERSIONS,
    DENSE_VECTORS,
    LEXICAL_VECTORS,
    MEMBERSHIPS,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.repositories import (
    SqlVectorRepository,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import SearchFilterV1
from tests.layer3_storage.support.vector_index_support import (
    ORG,
    FakeM04Client,
    Pipeline,
    all_pages,
    build_pipeline,
    synthetic_documents,
)

CORPUS = 391


@pytest.fixture(scope="module")
def corpus() -> tuple[Pipeline, list[Any]]:
    pipeline = build_pipeline(synthetic_documents(CORPUS))
    outcomes = pipeline.materialize("manifest-1", 1)
    return pipeline, outcomes


def _count(pipeline: Pipeline, table: Table) -> int:
    with pipeline.sessions() as session:
        return int(session.execute(select(func.count()).select_from(table)).scalar_one())


@pytest.mark.e2e
def test_391_chunks_materialize_and_reconcile_counts_roots_and_citations(
    corpus: tuple[Pipeline, list[Any]],
) -> None:
    pipeline, outcomes = corpus
    assert len(pipeline.run.chunk_sets) == CORPUS
    assert {outcome.status for outcome in outcomes} == {"COMPLETED"}
    assert _count(pipeline, CHUNK_VERSIONS) == CORPUS
    assert _count(pipeline, DENSE_VECTORS) == CORPUS == pipeline.run.dense["vector_count"]
    assert _count(pipeline, LEXICAL_VECTORS) == CORPUS == pipeline.run.lexical["vector_count"]
    with pipeline.sessions() as session:
        states = set(session.execute(select(ARTIFACT_VERSIONS.c.state)).scalars())
        repository = SqlVectorRepository(session)
        roots = {}
        for kind, built in (("DENSE", pipeline.run.dense), ("LEXICAL", pipeline.run.lexical)):
            key = ArtifactKey(ORG, str(built["embedding_set_id"]), 1, str(built["collection_root"]))
            rows = [item for item in repository.list_artifact_items(key) if item.item_kind == kind]
            roots[kind] = [item.owner_checksum for item in sorted(rows, key=lambda i: i.ordinal)]
        citations = session.execute(
            select(func.count())
            .select_from(CHUNK_VERSIONS)
            .where(CHUNK_VERSIONS.c.citation_checksum.is_not(None))
        ).scalar_one()
    assert states == {"VERIFIED"}
    assert dense_collection_root(roots["DENSE"]) == pipeline.run.dense["collection_root"]
    assert lexical_collection_root(roots["LEXICAL"]) == pipeline.run.lexical["collection_root"]
    assert citations == CORPUS


@pytest.mark.e2e
def test_omitted_entries_are_never_indexed_or_searchable() -> None:
    pipeline = build_pipeline(synthetic_documents(12))
    published = pipeline.run.chunk_sets[:10]  # two entries omitted by M08 (UNIT_QUALITY_FAILED)
    pipeline.materialize("manifest-1", 1, chunk_sets=published, embeddings=False)
    lexical = pipeline.tasks("manifest-1", 1, chunk_sets=())[0]
    result = pipeline.vector.materializer.run(lexical)  # type: ignore[union-attr]
    # The corpus-level set references omitted chunks: it fails closed instead of indexing them.
    assert result.status == "FAILED" and result.error_code == "L3-M02-REFERENCE-GAP"
    assert _count(pipeline, CHUNK_VERSIONS) == 10


@pytest.mark.e2e
def test_v1_partial_to_v2_add_remove_history_and_atomic_switch() -> None:
    pipeline = build_pipeline(synthetic_documents(8))
    sets = pipeline.run.chunk_sets
    pipeline.materialize("manifest-1", 1, chunk_sets=sets[:6], embeddings=False)
    assert (
        pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0).status
        == "APPLIED"
    )
    pipeline.materialize("manifest-2", 2, chunk_sets=sets[1:8])
    switched = pipeline.activate("manifest-2", 2, expected_previous=1, expected_projection=1)
    assert switched.status == "APPLIED"
    removed_chunk = pipeline.run.uow.store.get("chunk_sets", ORG, sets[0][0])["chunk_ids"][0]
    query = pipeline.dense_query("hồ sơ")
    current = pipeline.search(query, pipeline.current("manifest-2", 2, 2), limit=50)
    assert removed_chunk not in {hit.chunk_id for hit in current.hits}
    assert len(current.hits) == 7
    with pipeline.sessions() as session:
        historical = set(
            session.execute(
                select(MEMBERSHIPS.c.item_id).where(
                    MEMBERSHIPS.c.manifest_version == 1, MEMBERSHIPS.c.state == "HISTORICAL"
                )
            ).scalars()
        )
    assert removed_chunk in historical  # immutable history stays traceable for an audit pin


@pytest.mark.e2e
def test_crash_replay_and_conflict_keep_roots_and_zero_duplicates() -> None:
    m04 = FakeM04Client()
    pipeline = build_pipeline(synthetic_documents(40), m04=m04)
    pipeline.materialize("manifest-1", 1, embeddings=False)
    lexical = pipeline.tasks("manifest-1", 1)[-2]
    m04.fail_ack_once_at = 1
    with pytest.raises(RuntimeError):
        pipeline.vector.materializer.run(lexical)  # type: ignore[union-attr]
    assert pipeline.vector.materializer.run(lexical).artifact_state == "VERIFIED"  # type: ignore[union-attr]
    before = _count(pipeline, LEXICAL_VECTORS)
    page = next(all_pages(pipeline, lexical))
    conflict = pipeline.vector.write.write(page.model_copy(update={"page_checksum": "e" * 64}))
    assert conflict.status == "FAILED" and conflict.error.code == "L3-M02-INTEGRITY-CONFLICT"
    assert _count(pipeline, LEXICAL_VECTORS) == before == pipeline.run.lexical["vector_count"]


@pytest.mark.e2e
def test_security_and_filter_scenarios_on_the_current_head(
    corpus: tuple[Pipeline, list[Any]],
) -> None:
    pipeline, _ = corpus
    applied = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert applied.status in {"APPLIED", "UNCHANGED"}
    visibility = pipeline.current("manifest-1", 1, 1)
    filtered = pipeline.search(
        pipeline.lexical_query("giao hàng"),
        visibility,
        filters=SearchFilterV1(document_types=("FAQ",)),
        limit=20,
    )
    assert filtered.hits and {hit.document_type for hit in filtered.hits} == {"FAQ"}
    assert len(filtered.hits) == min(20, filtered.eligible_count or 0)
    denied = pipeline.search(pipeline.dense_query("hoàn tiền"), visibility, roles=("guest",))
    assert denied.status == "DENIED" and denied.hits == ()
    stale = pipeline.search(pipeline.dense_query("hoàn tiền"), pipeline.current("manifest-1", 1, 9))
    assert stale.status == "DENIED" and stale.error.code == "L3-M02-VISIBILITY-MISMATCH"
