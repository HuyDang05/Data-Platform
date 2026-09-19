"""Document index, snapshot, and chunk lifecycle rules for F004."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentIndex,
    DocumentIndexState,
    DocumentRole,
    DocumentVersion,
    IndexSnapshot,
    IndexSnapshotState,
    chunk_fingerprint,
    mark_indexed,
    retrieval_chunk_is_current,
)


def _now() -> datetime:
    return datetime(2026, 9, 19, tzinfo=UTC)


def test_indexed_requires_published_snapshot() -> None:
    tenant = "local-demo"
    asset_id = uuid4()
    source_id = uuid4()
    version = DocumentVersion(
        id=uuid4(),
        tenant_id=tenant,
        document_asset_id=asset_id,
        source_id=source_id,
        asset_version_number=1,
        content_checksum="a" * 64,
        mime_type="application/pdf",
        indexing_policy_version="indexing-policy-f004-v1",
        parser_profile="parser.pdf-text-pypdf.v1",
        created_at=_now(),
    )
    index = DocumentIndex(
        tenant_id=tenant,
        source_id=source_id,
        document_asset_id=asset_id,
        document_role=DocumentRole.OTHER,
        state=DocumentIndexState.INDEXING,
        current_document_version_id=version.id,
        current_index_snapshot_id=None,
        last_index_run_id=uuid4(),
        updated_at=_now(),
    )
    building = IndexSnapshot(
        id=uuid4(),
        tenant_id=tenant,
        document_version_id=version.id,
        state=IndexSnapshotState.BUILDING,
        chunk_count=0,
        warning_count=0,
        lexical_profile="lexical.postgres-fts-simple.v1",
        semantic_profile="embedding.disabled.v1",
        published_at=None,
        created_at=_now(),
    )
    with pytest.raises(ValueError, match="published"):
        mark_indexed(index, building)

    published = IndexSnapshot(
        id=uuid4(),
        tenant_id=tenant,
        document_version_id=version.id,
        state=IndexSnapshotState.PUBLISHED,
        chunk_count=3,
        warning_count=0,
        lexical_profile="lexical.postgres-fts-simple.v1",
        semantic_profile="embedding.disabled.v1",
        published_at=_now(),
        created_at=_now(),
    )
    indexed = mark_indexed(index, published)
    assert indexed.state is DocumentIndexState.INDEXED
    assert indexed.current_index_snapshot_id == published.id


def test_default_retrieval_excludes_superseded_and_unpublished_chunks() -> None:
    snapshot = IndexSnapshot(
        id=uuid4(),
        tenant_id="local-demo",
        document_version_id=uuid4(),
        state=IndexSnapshotState.PUBLISHED,
        chunk_count=1,
        warning_count=0,
        lexical_profile="lexical.postgres-fts-simple.v1",
        semantic_profile="embedding.disabled.v1",
        published_at=_now(),
        created_at=_now(),
    )
    active_fingerprint = chunk_fingerprint(
        document_version_id=snapshot.document_version_id,
        location="heading:Payroll",
        text_checksum="b" * 64,
        chunker_profile="chunker.structure-f004.v1",
        overlap_policy="80",
    )
    assert len(active_fingerprint) == 64
    assert retrieval_chunk_is_current(
        chunk_state=ChunkLifecycleState.ACTIVE,
        snapshot_state=snapshot.state,
        snapshot_is_current=True,
    )
    assert not retrieval_chunk_is_current(
        chunk_state=ChunkLifecycleState.SUPERSEDED,
        snapshot_state=snapshot.state,
        snapshot_is_current=True,
    )
    assert not retrieval_chunk_is_current(
        chunk_state=ChunkLifecycleState.ACTIVE,
        snapshot_state=IndexSnapshotState.BUILDING,
        snapshot_is_current=False,
    )
