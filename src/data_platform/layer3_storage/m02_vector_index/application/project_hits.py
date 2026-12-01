"""Response projection: rank, score, membership state, classification, citation and evidence.

The projection never carries text, vectors, payload references or a hybrid/RRF score.
"""

from __future__ import annotations

from typing import Literal, cast

from data_platform.layer3_storage.m02_vector_index.domain.identities import ChunkKey
from data_platform.layer3_storage.m02_vector_index.ports import HitMetadata, RankedResult
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    EvidencePointerV1,
    VectorSearchErrorV1,
    VectorSearchHitV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.search import SearchErrorCode

SearchPathName = Literal["EXACT", "HNSW_STRICT_ITERATIVE", "HNSW_BOUNDED_WITH_EXACT_FALLBACK"]


def project_hits(
    request: VectorSearchRequestV1,
    ranked: RankedResult,
    metadata: dict[ChunkKey, HitMetadata],
    *,
    search_path: SearchPathName,
) -> VectorSearchResponseV1:
    hits: list[VectorSearchHitV1] = []
    for scored in ranked.hits[: request.limit]:
        key = ChunkKey(request.organization_id, scored.chunk_id, scored.chunk_version)
        row = metadata.get(key)
        if row is None:
            # A hit without a resolvable lineage is dropped, never returned untraceable.
            continue
        hits.append(
            VectorSearchHitV1(
                rank=len(hits) + 1,
                score=round(scored.score, 6),
                chunk_id=row.chunk_id,
                chunk_version=row.chunk_version,
                artifact_id=row.artifact_id,
                artifact_version=row.artifact_version,
                artifact_checksum=row.artifact_checksum,
                manifest_id=request.visibility.manifest_id,
                manifest_version=request.visibility.manifest_version,
                profile_root=request.profile_root,
                membership_state="CURRENT" if row.membership_state == "CURRENT" else "HISTORICAL",
                classification=cast(
                    Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"], row.classification
                ),
                asset_id=row.asset_id,
                document_id=row.document_id,
                document_type=row.document_type,
                citation=EvidencePointerV1(
                    citation_map_id=row.citation_map_id,
                    citation_map_version=row.citation_map_version,
                    citation_checksum=row.citation_checksum,
                    evidence_reference_ids=row.evidence_reference_ids,
                ),
            )
        )
    return VectorSearchResponseV1(
        organization_id=request.organization_id,
        correlation_id=request.correlation_id,
        status="OK",
        mode=request.query.mode,
        profile_root=request.profile_root,
        search_path=search_path,
        eligible_count=ranked.eligible_count,
        hits=tuple(hits),
    )


def denied_response(
    request: VectorSearchRequestV1, code: str, *, search_path: SearchPathName = "EXACT"
) -> VectorSearchResponseV1:
    status: Literal["DENIED", "NOT_READY", "FAILED"] = (
        "NOT_READY"
        if code == "L3-M02-NOT-READY"
        else "FAILED"
        if code in {"L3-M02-RETRYABLE-STORE", "L3-M02-QUERY-INVALID"}
        else "DENIED"
    )
    return VectorSearchResponseV1(
        organization_id=request.organization_id,
        correlation_id=request.correlation_id,
        status=status,
        mode=request.query.mode,
        profile_root=request.profile_root,
        search_path=search_path,
        error=VectorSearchErrorV1(
            code=cast(SearchErrorCode, code),
            retryable=code == "L3-M02-RETRYABLE-STORE",
            safe_message="vector search rejected",
        ),
    )


__all__ = ["SearchPathName", "denied_response", "project_hits"]
