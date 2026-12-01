"""Authorized dense (B) top-k: exact cosine oracle, gated HNSW and exact fallback (BR07-BR10)."""

from __future__ import annotations

from data_platform.layer3_storage.m02_vector_index.application.project_hits import (
    SearchPathName,
    denied_response,
    project_hits,
)
from data_platform.layer3_storage.m02_vector_index.application.search_common import SearchContext
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    SEARCH_ERROR_CODES,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.domain.identities import ChunkKey
from data_platform.layer3_storage.m02_vector_index.domain.search import validate_dense_query
from data_platform.layer3_storage.m02_vector_index.ports import DenseSearchExecutor, RankedResult
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    DenseQueryV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)


def needs_exact_fallback(result: RankedResult, limit: int) -> bool:
    """Approximate output is accepted only when it returned the full available eligible top-k."""
    return len(result.hits) < min(limit, result.eligible_count)


class SearchDense:
    def __init__(
        self,
        context: SearchContext,
        exact: DenseSearchExecutor,
        approximate: DenseSearchExecutor | None = None,
    ) -> None:
        self._context = context
        self._exact = exact
        self._approximate = approximate

    def execute(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1:
        path: SearchPathName = "EXACT"
        try:
            if not isinstance(request.query, DenseQueryV1):
                raise ValueError("dense search requires a dense query")
            resolved = self._context.resolve(request, "DENSE")
            dense_profile = resolved.profile.dense
            assert dense_profile is not None  # noqa: S101 - guaranteed by kind check
            values = tuple(request.query.values)
            validate_dense_query(values, dense_profile.dimension)
            mode = self._context.capability.selected_dense_mode(request.requested_path)
            fallback = False
            if mode != "EXACT" and self._approximate is not None:
                ranked = self._approximate.search(resolved.scope, values)
                path = mode
                if needs_exact_fallback(ranked, request.limit):
                    ranked = self._exact.search(resolved.scope, values)
                    path, fallback = "EXACT", True
            else:
                ranked = self._exact.search(resolved.scope, values)
            keys = tuple(
                ChunkKey(request.organization_id, hit.chunk_id, hit.chunk_version)
                for hit in ranked.hits
            )
            metadata = self._context.repository.load_hit_metadata(
                request.organization_id,
                resolved.scope.manifest_id,
                resolved.scope.manifest_version,
                keys,
            )
            response = project_hits(request, ranked, metadata, search_path=path)
            self._context.record(
                request,
                "OK",
                path=path,
                hits=len(response.hits),
                eligible=ranked.eligible_count,
                fallback=fallback,
            )
            return response
        except Exception as error:
            code = safe_code(error, SEARCH_ERROR_CODES)
            if isinstance(error, ValueError) and code == "L3-M02-RETRYABLE-STORE":
                code = "L3-M02-QUERY-INVALID"
            self._context.record(request, code, path=path, hits=0, eligible=0)
            return denied_response(request, code, search_path=path)


__all__ = ["SearchDense", "needs_exact_fallback"]
