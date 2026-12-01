"""Exact, filter-aware dense cosine search — the correctness oracle (BR07/BR10).

Every eligibility predicate (tenant, manifest membership state for both the vector and its chunk,
profile root, asset/document/type/classification) is part of the SQL statement. On PostgreSQL the
score is pgvector cosine (``1 - (embedding <=> q)``) with index scans disabled so the plan is a
true exact scan; other dialects (local tests only) compute the same dot product over the
SQL-filtered rows.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Select, and_, bindparam, func, literal, select, text
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from data_platform.layer3_storage.m02_vector_index.ports import (
    RankedResult,
    ScoredChunk,
    SearchScope,
)

from .models import CHUNK_VERSIONS, DENSE_VECTORS, MEMBERSHIPS, Vector1024


def eligibility(
    vector_table: Any, item_kind: str, scope: SearchScope
) -> tuple[Any, ColumnElement[bool]]:
    """FROM clause and WHERE predicate of eligible vector rows (no post-filtering)."""
    vector_member = MEMBERSHIPS.alias("vector_member")
    chunk_member = MEMBERSHIPS.alias("chunk_member")
    chunk = CHUNK_VERSIONS
    joined = (
        vector_table.join(
            vector_member,
            and_(
                vector_member.c.organization_id == vector_table.c.organization_id,
                vector_member.c.item_kind == item_kind,
                vector_member.c.item_id
                == vector_table.c.profile_root + literal(":") + vector_table.c.chunk_id,
                vector_member.c.item_version == vector_table.c.chunk_version,
                vector_member.c.manifest_id == scope.manifest_id,
                vector_member.c.manifest_version == scope.manifest_version,
                vector_member.c.state.in_(scope.membership_states),
            ),
        )
        .join(
            chunk,
            and_(
                chunk.c.organization_id == vector_table.c.organization_id,
                chunk.c.chunk_id == vector_table.c.chunk_id,
                chunk.c.chunk_version == vector_table.c.chunk_version,
            ),
        )
        .join(
            chunk_member,
            and_(
                chunk_member.c.organization_id == chunk.c.organization_id,
                chunk_member.c.item_kind == "CHUNK",
                chunk_member.c.item_id == chunk.c.chunk_id,
                chunk_member.c.item_version == chunk.c.chunk_version,
                chunk_member.c.manifest_id == scope.manifest_id,
                chunk_member.c.manifest_version == scope.manifest_version,
                chunk_member.c.state.in_(scope.membership_states),
            ),
        )
    )
    conditions = [
        vector_table.c.organization_id == scope.organization_id,
        vector_table.c.profile_root == scope.profile_root,
        chunk.c.classification.in_(scope.classifications),
    ]
    if scope.asset_ids:
        conditions.append(chunk.c.asset_id.in_(scope.asset_ids))
    if scope.document_ids:
        conditions.append(chunk.c.document_id.in_(scope.document_ids))
    if scope.document_types:
        conditions.append(chunk.c.document_type.in_(scope.document_types))
    return joined, and_(*conditions)


def eligible_count(session: Session, vector_table: Any, item_kind: str, scope: SearchScope) -> int:
    joined, where = eligibility(vector_table, item_kind, scope)
    statement: Select[Any] = select(func.count()).select_from(joined).where(where)
    return int(session.execute(statement).scalar_one())


def _python_rank(rows: list[Any], query: tuple[float, ...], limit: int) -> list[ScoredChunk]:
    scored = [
        ScoredChunk(
            row.chunk_id,
            row.chunk_version,
            sum(a * b for a, b in zip(query, row.embedding, strict=True)),
        )
        for row in rows
    ]
    scored.sort(key=lambda item: (-item.score, item.chunk_id, item.chunk_version))
    return scored[:limit]


class SqlExactDenseSearch:
    def __init__(self, session: Session) -> None:
        self._session = session

    def search(self, scope: SearchScope, query: tuple[float, ...]) -> RankedResult:
        if not scope.classifications:
            return RankedResult((), 0, 0)
        joined, where = eligibility(DENSE_VECTORS, "DENSE", scope)
        count = eligible_count(self._session, DENSE_VECTORS, "DENSE", scope)
        if self._session.get_bind().dialect.name != "postgresql":
            rows = self._session.execute(
                select(
                    DENSE_VECTORS.c.chunk_id,
                    DENSE_VECTORS.c.chunk_version,
                    DENSE_VECTORS.c.embedding,
                )
                .select_from(joined)
                .where(where)
            ).all()
            return RankedResult(
                tuple(_python_rank(list(rows), query, scope.limit)), count, len(rows)
            )
        vector = bindparam("query_vector", query, type_=Vector1024())
        distance = DENSE_VECTORS.c.embedding.op("<=>")(vector)
        with self._session.begin_nested():
            self._session.execute(text("SET LOCAL enable_indexscan = off"))
            self._session.execute(text("SET LOCAL enable_bitmapscan = off"))
            rows = self._session.execute(
                select(
                    DENSE_VECTORS.c.chunk_id,
                    DENSE_VECTORS.c.chunk_version,
                    (literal(1.0) - distance).label("score"),
                )
                .select_from(joined)
                .where(where)
                .order_by(distance, DENSE_VECTORS.c.chunk_id, DENSE_VECTORS.c.chunk_version)
                .limit(scope.limit)
            ).all()
        return RankedResult(
            tuple(ScoredChunk(row.chunk_id, row.chunk_version, float(row.score)) for row in rows),
            count,
            count,
        )


__all__ = ["SqlExactDenseSearch", "eligibility", "eligible_count"]
