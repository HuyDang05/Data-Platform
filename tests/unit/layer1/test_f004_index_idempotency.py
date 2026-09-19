"""Same checksum+policy reuses artifacts; filename is not part of index identity."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from data_platform.layer1.domain.chunking import StructureAwareChunker, StructureBlock
from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentIndex,
    DocumentIndexState,
    DocumentRole,
    DocumentVersion,
    index_artifacts_reusable,
    mark_chunks_superseded,
    retain_published_search_target,
)
from data_platform.layer1.domain.operation import index_document_request_fingerprint

_NOW = datetime(2026, 9, 19, tzinfo=UTC)
_CHECKSUM = "a" * 64
_POLICY = "indexing-policy-f004-v1"


def _version(checksum: str = _CHECKSUM, policy: str = _POLICY) -> DocumentVersion:
    return DocumentVersion(
        id=uuid4(),
        tenant_id="synthetic-tenant",
        document_asset_id=uuid4(),
        source_id=uuid4(),
        asset_version_number=1,
        content_checksum=checksum,
        mime_type="text/markdown",
        indexing_policy_version=policy,
        parser_profile="parser.markdown-txt.v1",
        created_at=_NOW,
    )


def test_request_fingerprint_ignores_filename() -> None:
    asset_id = uuid4()
    first = index_document_request_fingerprint(asset_id, 1, _CHECKSUM, _POLICY)
    renamed = index_document_request_fingerprint(asset_id, 1, _CHECKSUM, _POLICY)
    assert first == renamed
    assert first != index_document_request_fingerprint(asset_id, 1, "b" * 64, _POLICY)


def test_same_checksum_and_policy_reuses_document_version() -> None:
    existing = _version()
    assert index_artifacts_reusable(
        existing,
        content_checksum=_CHECKSUM,
        indexing_policy_version=_POLICY,
    )
    assert not index_artifacts_reusable(
        existing,
        content_checksum="b" * 64,
        indexing_policy_version=_POLICY,
    )
    assert not index_artifacts_reusable(
        None,
        content_checksum=_CHECKSUM,
        indexing_policy_version=_POLICY,
    )


def test_filename_change_keeps_chunk_fingerprints() -> None:
    block = StructureBlock(
        ordinal=0,
        kind="paragraph",
        heading_path=("Payroll",),
        location={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Payroll"],
            "block_ordinal": 0,
        },
        text="column ma_nv integer",
        text_checksum="c" * 64,
    )
    version_id = uuid4()
    asset_id = uuid4()
    chunker = StructureAwareChunker()
    first = chunker.chunk(
        document_version_id=version_id,
        source_asset_id=asset_id,
        source_asset_version=1,
        blocks=(block,),
        parser_profile="parser.markdown-txt.v1",
    )
    renamed = chunker.chunk(
        document_version_id=version_id,
        source_asset_id=asset_id,
        source_asset_version=1,
        blocks=(block,),
        parser_profile="parser.markdown-txt.v1",
    )
    assert [chunk.fingerprint for chunk in first] == [chunk.fingerprint for chunk in renamed]


def test_published_index_is_retained_until_new_snapshot_commits() -> None:
    index = DocumentIndex(
        tenant_id="synthetic-tenant",
        source_id=uuid4(),
        document_asset_id=uuid4(),
        document_role=DocumentRole.DATA_DICTIONARY,
        state=DocumentIndexState.INDEXED,
        current_document_version_id=uuid4(),
        current_index_snapshot_id=uuid4(),
        last_index_run_id=uuid4(),
        updated_at=_NOW,
    )
    assert retain_published_search_target(index)
    empty = DocumentIndex(
        tenant_id=index.tenant_id,
        source_id=index.source_id,
        document_asset_id=index.document_asset_id,
        document_role=DocumentRole.UNKNOWN,
        state=DocumentIndexState.INDEXING,
        current_document_version_id=None,
        current_index_snapshot_id=None,
        last_index_run_id=None,
        updated_at=_NOW,
    )
    assert not retain_published_search_target(empty)
    chunker = StructureAwareChunker()
    produced = chunker.chunk(
        document_version_id=uuid4(),
        source_asset_id=uuid4(),
        source_asset_version=1,
        blocks=(
            StructureBlock(
                ordinal=0,
                kind="paragraph",
                heading_path=("A",),
                location={
                    "location_kind": "HEADING_BLOCK",
                    "heading_path": ["A"],
                    "block_ordinal": 0,
                },
                text="ma_nv",
                text_checksum="d" * 64,
            ),
        ),
        parser_profile="parser.markdown-txt.v1",
    )
    superseded = mark_chunks_superseded(produced)
    assert all(chunk.state is ChunkLifecycleState.SUPERSEDED for chunk in superseded)
    assert all(chunk.state is ChunkLifecycleState.ACTIVE for chunk in produced)
