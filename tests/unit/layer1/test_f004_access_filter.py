"""Unauthorized chunks are dropped before return; ACCESS_FILTERED is not FAILED."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.contracts.errors import Layer1V4ErrorCode
from data_platform.layer1.domain.access import (
    ACCESS_FILTERED_CODE,
    RESTRICTED_PRINCIPAL,
    apply_access_filter,
    document_is_restricted,
)
from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentChunk,
    DocumentRole,
)
from data_platform.layer1.domain.retrieval import (
    MIN_SCORE,
    LexicalHit,
    RetrievalStatus,
    decide_retrieval,
)


def _hit(
    text: str,
    title: str,
    *,
    tenant: str = "synthetic-tenant",
    score: float = 0.9,
) -> LexicalHit:
    chunk = DocumentChunk(
        id=uuid4(),
        fingerprint="c" * 64,
        tenant_id=tenant,
        document_version_id=uuid4(),
        source_asset_id=uuid4(),
        source_asset_version=1,
        snapshot_id=uuid4(),
        position=0,
        heading_path=("Section",),
        location={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Section"],
            "block_ordinal": 0,
        },
        text=text,
        content_checksum="d" * 64,
        parser_profile="parser.markdown-txt.v1",
        chunker_profile="chunker.structure-f004.v1",
        state=ChunkLifecycleState.ACTIVE,
        exact_terms=(),
    )
    return LexicalHit(
        chunk=chunk,
        lexical_score=score,
        exact_match=False,
        document_role=DocumentRole.DATA_DICTIONARY,
        document_title=title,
        fused_score=score,
    )


def test_restricted_chunks_are_dropped_before_package_assembly() -> None:
    payroll = _hit("payroll dictionary ma_nv", "data-dictionary-payroll.docx")
    restricted = _hit("ma_nv restricted notes", "restricted.md")
    decision = apply_access_filter(
        (payroll, restricted),
        tenant_id="synthetic-tenant",
        principal_id="local-developer",
    )
    assert [hit.document_title for hit in decision.allowed] == ["data-dictionary-payroll.docx"]
    assert decision.filtered_count == 1
    assert not decision.all_relevant_denied
    ranked = decide_retrieval(decision.allowed, min_score=MIN_SCORE)
    assert ranked.status is RetrievalStatus.SUCCEEDED
    assert all(not document_is_restricted(hit.document_title) for hit in ranked.hits)


def test_all_relevant_denied_is_access_filtered_not_failed() -> None:
    restricted = _hit("ma_nv restricted notes", "restricted.md")
    decision = apply_access_filter(
        (restricted,),
        tenant_id="synthetic-tenant",
        principal_id="local-developer",
    )
    ranked = decide_retrieval(decision.allowed, min_score=MIN_SCORE)
    assert decision.all_relevant_denied
    assert decision.status_if_empty is RetrievalStatus.ACCESS_FILTERED
    assert ranked.status is RetrievalStatus.NO_RESULT
    assert Layer1V4ErrorCode.ACCESS_FILTERED.value == ACCESS_FILTERED_CODE
    assert ACCESS_FILTERED_CODE != "FAILED"
    assert Layer1V4ErrorCode.ACCESS_FILTERED is not Layer1V4ErrorCode.PARSE_FAILED
    assert decision.allowed == ()


def test_authorized_principal_keeps_restricted_document() -> None:
    restricted = _hit("ma_nv restricted notes", "restricted.md")
    decision = apply_access_filter(
        (restricted,),
        tenant_id="synthetic-tenant",
        principal_id=RESTRICTED_PRINCIPAL,
    )
    assert decision.filtered_count == 0
    assert decision.allowed[0].document_title == "restricted.md"
