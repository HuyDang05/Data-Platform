"""Capability-gated HNSW candidates with strict iterative scan or bounded search (BR10).

Used only when CP00 proved pgvector support and CP04 parity passed. The application falls back to
the exact executor whenever the approximate result misses part of the eligible top-k.
"""

from __future__ import annotations

from sqlalchemy import bindparam, literal, select, text
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.domain.errors import NotReady
from data_platform.layer3_storage.m02_vector_index.ports import (
    RankedResult,
    ScoredChunk,
    SearchScope,
)

from .dense_exact import eligibility, eligible_count
from .models import DENSE_VECTORS, Vector1024


class SqlHnswDenseSearch:
    def __init__(
        self,
        session: Session,
        *,
        ef_search: int = 100,
        strict_iterative: bool = True,
        max_scan_tuples: int = 20_000,
    ) -> None:
        if not 1 <= ef_search <= 1000 or not 1 <= max_scan_tuples <= 1_000_000:
            raise ValueError("HNSW search bounds are out of range")
        self._session = session
        self._ef_search = ef_search
        self._strict_iterative = strict_iterative
        self._max_scan_tuples = max_scan_tuples

    def search(self, scope: SearchScope, query: tuple[float, ...]) -> RankedResult:
        if self._session.get_bind().dialect.name != "postgresql":
            raise NotReady("HNSW requires PostgreSQL with pgvector")
        if not scope.classifications:
            return RankedResult((), 0, 0)
        joined, where = eligibility(DENSE_VECTORS, "DENSE", scope)
        count = eligible_count(self._session, DENSE_VECTORS, "DENSE", scope)
        vector = bindparam("query_vector", query, type_=Vector1024())
        distance = DENSE_VECTORS.c.embedding.op("<=>")(vector)
        with self._session.begin_nested():
            self._session.execute(
                text("SELECT set_config('hnsw.ef_search', :value, true)"),
                {"value": str(self._ef_search)},
            )
            if self._strict_iterative:
                self._session.execute(
                    text("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
                )
                self._session.execute(
                    text("SELECT set_config('hnsw.max_scan_tuples', :value, true)"),
                    {"value": str(self._max_scan_tuples)},
                )
            rows = self._session.execute(
                select(
                    DENSE_VECTORS.c.chunk_id,
                    DENSE_VECTORS.c.chunk_version,
                    (literal(1.0) - distance).label("score"),
                )
                .select_from(joined)
                .where(where)
                .order_by(distance)
                .limit(scope.limit)
            ).all()
        hits = tuple(ScoredChunk(row.chunk_id, row.chunk_version, float(row.score)) for row in rows)
        return RankedResult(hits, count, None)


__all__ = ["SqlHnswDenseSearch"]
