"""Exact lexical ranking: dot product of prepared query weights and stored M07 term weights.

Term rows are the authority (an optional sparsevec column is only a derived projection). No
tokenization, vocabulary building or IDF/BM25 recomputation happens here. Ties break by chunk id.
"""

from __future__ import annotations

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.ports import (
    RankedResult,
    ScoredChunk,
    SearchScope,
)

from .dense_exact import eligibility
from .models import LEXICAL_TERM_WEIGHTS, LEXICAL_VECTORS


class SqlLexicalSearch:
    def __init__(self, session: Session) -> None:
        self._session = session

    def search(self, scope: SearchScope, query: dict[int, float]) -> RankedResult:
        if not scope.classifications or not query:
            return RankedResult((), 0, 0)
        joined, where = eligibility(LEXICAL_VECTORS, "LEXICAL", scope)
        weights = LEXICAL_TERM_WEIGHTS
        joined = joined.join(
            weights,
            and_(
                weights.c.organization_id == LEXICAL_VECTORS.c.organization_id,
                weights.c.profile_root == LEXICAL_VECTORS.c.profile_root,
                weights.c.chunk_id == LEXICAL_VECTORS.c.chunk_id,
                weights.c.chunk_version == LEXICAL_VECTORS.c.chunk_version,
            ),
        )
        query_weight = case(
            {term: weight for term, weight in sorted(query.items())},
            value=weights.c.term_id,
            else_=0.0,
        )
        score = func.sum(weights.c.weight * query_weight).label("score")
        grouped = (
            select(LEXICAL_VECTORS.c.chunk_id, LEXICAL_VECTORS.c.chunk_version, score)
            .select_from(joined)
            .where(where, weights.c.term_id.in_(sorted(query)))
            .group_by(LEXICAL_VECTORS.c.chunk_id, LEXICAL_VECTORS.c.chunk_version)
        ).subquery()
        count = int(
            self._session.execute(
                select(func.count()).select_from(grouped).where(grouped.c.score > 0)
            ).scalar_one()
        )
        rows = self._session.execute(
            select(grouped.c.chunk_id, grouped.c.chunk_version, grouped.c.score)
            .where(grouped.c.score > 0)
            .order_by(grouped.c.score.desc(), grouped.c.chunk_id, grouped.c.chunk_version)
            .limit(scope.limit)
        ).all()
        return RankedResult(
            tuple(ScoredChunk(row.chunk_id, row.chunk_version, float(row.score)) for row in rows),
            count,
            count,
        )


__all__ = ["SqlLexicalSearch"]
