"""Authorized lexical (A) top-k over preserved M07 term weights (BR02/BR07/BR08).

The query arrives as term ids/weights prepared by Layer 4 under the exact vocabulary; M02 does
not tokenize, rebuild a vocabulary or recompute IDF/BM25, and never fuses with dense (no RRF).
"""

from __future__ import annotations

from data_platform.layer3_storage.m02_vector_index.application.project_hits import (
    denied_response,
    project_hits,
)
from data_platform.layer3_storage.m02_vector_index.application.search_common import SearchContext
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    SEARCH_ERROR_CODES,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.domain.identities import ChunkKey
from data_platform.layer3_storage.m02_vector_index.domain.search import validate_lexical_query
from data_platform.layer3_storage.m02_vector_index.ports import LexicalSearchExecutor
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    LexicalQueryV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)


class SearchLexical:
    def __init__(self, context: SearchContext, executor: LexicalSearchExecutor) -> None:
        self._context = context
        self._executor = executor

    def execute(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1:
        try:
            if not isinstance(request.query, LexicalQueryV1):
                raise ValueError("lexical search requires a lexical query")
            resolved = self._context.resolve(request, "LEXICAL")
            lexical_profile = resolved.profile.lexical
            assert lexical_profile is not None  # noqa: S101 - guaranteed by kind check
            query = validate_lexical_query(
                tuple((item.term_id, item.weight) for item in request.query.weights),
                lexical_profile,
                request.query.vocabulary_root,
            )
            ranked = self._executor.search(resolved.scope, query)
            metadata = self._context.repository.load_hit_metadata(
                request.organization_id,
                resolved.scope.manifest_id,
                resolved.scope.manifest_version,
                tuple(
                    ChunkKey(request.organization_id, hit.chunk_id, hit.chunk_version)
                    for hit in ranked.hits
                ),
            )
            response = project_hits(request, ranked, metadata, search_path="EXACT")
            self._context.record(
                request, "OK", path="EXACT", hits=len(response.hits), eligible=ranked.eligible_count
            )
            return response
        except Exception as error:
            code = safe_code(error, SEARCH_ERROR_CODES)
            if isinstance(error, ValueError) and code == "L3-M02-RETRYABLE-STORE":
                code = "L3-M02-QUERY-INVALID"
            self._context.record(request, code, path="EXACT", hits=0, eligible=0)
            return denied_response(request, code)


__all__ = ["SearchLexical"]
