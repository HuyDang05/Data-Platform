"""Adapter for the DRAFT public L3-M02 vector search port."""

from __future__ import annotations

from typing import Literal, cast

from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    AuthorizationContextV1,
    ChunkContentKeyV1,
    ChunkContentPortV1,
    ChunkContentRequestV1,
    CurrentVisibilityV1,
    DenseQueryV1,
    LexicalQueryV1,
    PinnedManifestVisibilityV1,
    QueryTermWeightV1,
    SearchFilterV1,
    VectorSearchPortV1,
    VectorSearchRequestV1,
)

from ..application.ports import (
    PreparedDenseQuery,
    PreparedLexicalQuery,
    SearchStatus,
    VectorSearchOutcome,
    VectorSearchRequest,
)
from ..domain.candidates import CandidateIdentity, CandidateMetadata, ModalityCandidate
from ..domain.values import Classification, EvidencePointer, Modality, SearchPath
from ..public.v1.retrieval import (
    HydratedContentV1,
    HydratedSegmentV1,
    SemanticCandidateV1,
    SemanticExecutionRequestV1,
)


class L3VectorSearchAdapter:
    def __init__(self, port: VectorSearchPortV1) -> None:
        self._port = port

    def search(self, request: VectorSearchRequest) -> VectorSearchOutcome:
        query = request.query
        public_query: LexicalQueryV1 | DenseQueryV1
        if isinstance(query, PreparedLexicalQuery):
            public_query = LexicalQueryV1(
                vocabulary_root=query.vocabulary_root,
                weights=tuple(
                    QueryTermWeightV1(term_id=item.term_id, weight=item.weight)
                    for item in query.weights
                ),
                query_checksum=query.query_checksum,
            )
            modality = Modality.LEXICAL
        elif isinstance(query, PreparedDenseQuery):
            public_query = DenseQueryV1(values=query.values, query_checksum=query.query_checksum)
            modality = Modality.DENSE
        else:
            raise TypeError("unsupported prepared query")
        binding = request.binding
        visibility: CurrentVisibilityV1 | PinnedManifestVisibilityV1
        if binding.mode.value == "CURRENT":
            visibility = CurrentVisibilityV1(
                scope_key=binding.scope_key,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                manifest_checksum=binding.manifest_checksum,
                receipt_id=str(binding.receipt_id),
                receipt_checksum=str(binding.receipt_checksum),
                projection_version=int(binding.projection_version or 0),
            )
        else:
            visibility = PinnedManifestVisibilityV1(
                scope_key=binding.scope_key,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                manifest_checksum=binding.manifest_checksum,
                historical_access_reason=str(binding.historical_access_reason),
            )
        auth = request.authorization
        public_request = VectorSearchRequestV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            authorization=AuthorizationContextV1(
                principal_id=auth.principal_id,
                roles=auth.roles,
                data_scopes=auth.permitted_scope_keys,
                purpose_code=auth.purpose_code,
                policy_version=auth.policy.version,
            ),
            visibility=visibility,
            profile_root=request.profile_root,
            query=public_query,
            filter=SearchFilterV1(
                asset_ids=request.effective_filter.asset_ids,
                document_ids=request.effective_filter.document_ids,
                document_types=request.effective_filter.document_types,
                classifications=tuple(
                    item.value for item in request.effective_filter.classifications
                ),
            ),
            limit=request.limit,
            requested_path=cast("Literal['AUTO', 'EXACT']", request.requested_path),
        )
        response = self._port.search(public_request)
        candidates = tuple(
            ModalityCandidate(
                CandidateIdentity(
                    response.organization_id,
                    binding.scope_key,
                    hit.manifest_id,
                    hit.manifest_version,
                    hit.profile_root,
                    hit.chunk_id,
                    hit.chunk_version,
                ),
                CandidateMetadata(
                    binding.manifest_checksum,
                    hit.artifact_id,
                    hit.artifact_version,
                    hit.artifact_checksum,
                    hit.membership_state,
                    Classification(hit.classification),
                    EvidencePointer(
                        hit.citation.citation_map_id,
                        hit.citation.citation_map_version,
                        hit.citation.citation_checksum,
                        hit.citation.evidence_reference_ids,
                    ),
                    hit.asset_id,
                    hit.document_id,
                    hit.document_type,
                ),
                modality,
                hit.rank,
                hit.score,
                SearchPath(response.search_path),
            )
            for hit in response.hits
        )
        return VectorSearchOutcome(
            SearchStatus(response.status),
            modality,
            response.profile_root,
            SearchPath(response.search_path),
            candidates,
            response.error.code if response.error is not None else None,
            response.error.retryable if response.error is not None else False,
        )


class L3ChunkContentAdapter:
    """Hydrate final candidates through the L3-M02 ``ChunkContentPortV1`` (one bounded call).

    Same principal, purpose, scopes and visibility tuple as the search that produced the hits;
    content is accepted only for the hit's exact citation checksum. Absent keys stay pointer-only.
    """

    def __init__(self, port: ChunkContentPortV1, max_code_points_per_chunk: int = 1200) -> None:
        self._port = port
        self._budget = max_code_points_per_chunk

    def hydrate(
        self,
        request: SemanticExecutionRequestV1,
        candidates: tuple[SemanticCandidateV1, ...],
    ) -> dict[tuple[str, int], HydratedContentV1]:
        if not candidates:
            return {}
        binding = request.binding
        visibility: CurrentVisibilityV1 | PinnedManifestVisibilityV1
        if binding.mode == "CURRENT":
            visibility = CurrentVisibilityV1(
                scope_key=binding.scope_key,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                manifest_checksum=binding.manifest_checksum,
                receipt_id=binding.receipt_id,
                receipt_checksum=binding.receipt_checksum,
                projection_version=binding.projection_version,
            )
        else:
            visibility = PinnedManifestVisibilityV1(
                scope_key=binding.scope_key,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                manifest_checksum=binding.manifest_checksum,
                historical_access_reason=binding.historical_access_reason,
            )
        auth = request.authorization
        result = self._port.read_content(
            ChunkContentRequestV1(
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                authorization=AuthorizationContextV1(
                    principal_id=auth.principal_id,
                    roles=auth.roles,
                    data_scopes=auth.permitted_scope_keys,
                    purpose_code=auth.purpose_code,
                    policy_version=auth.policy.version,
                ),
                visibility=visibility,
                chunks=tuple(
                    ChunkContentKeyV1(
                        chunk_id=item.chunk_id,
                        chunk_version=item.chunk_version,
                        citation_checksum=item.citation.citation_checksum,
                    )
                    for item in candidates
                ),
                max_code_points_per_chunk=self._budget,
            )
        )
        if result.status != "OK" or result.organization_id != request.organization_id:
            return {}
        wanted = {(item.chunk_id, item.chunk_version): item for item in candidates}
        hydrated: dict[tuple[str, int], HydratedContentV1] = {}
        for content in result.items:
            key = (content.chunk_id, content.chunk_version)
            candidate = wanted.get(key)
            if (
                candidate is None
                or not content.segments
                or content.citation_checksum != candidate.citation.citation_checksum
                or content.artifact_id != candidate.artifact_id
                or content.artifact_version != candidate.artifact_version
            ):
                continue  # never attach content that is not bound to this exact hit
            hydrated[key] = HydratedContentV1(
                text_checksum=content.text_checksum,
                rendered_length_cp=content.rendered_length_cp,
                citation_checksum=content.citation_checksum,
                segments=tuple(
                    HydratedSegmentV1(
                        start_cp=segment.start_cp,
                        end_cp_exclusive=segment.end_cp_exclusive,
                        kind=segment.kind,
                        source_span_ref=segment.source_span_ref,
                        text=segment.text,
                    )
                    for segment in content.segments
                ),
                truncated=content.truncated,
            )
        return hydrated


__all__ = ["L3ChunkContentAdapter", "L3VectorSearchAdapter"]
