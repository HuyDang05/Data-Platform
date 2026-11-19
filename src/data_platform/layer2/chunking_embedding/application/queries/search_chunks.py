"""Evaluation retrieval over the sealed current embedding sets (A, B and C = hybrid).

This is a read-only demonstration/evaluation query, not a vector index: it
scores the whole (small) corpus in memory.  Results carry chunk identities and
scores only; vectors never leave M07.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from ...domain.lexical import (
    LexicalProfile,
    SparseVector,
    build_folded_index,
    canonicalize_sparse,
    query_vector,
    score,
)
from ...ports.pipeline import DenseEncoderPort, PolicyCatalogPort, StoreUnitOfWorkFactory
from ...public.v1.pipeline import ChunkSearchHitV1, ChunkSearchRequestV1, ChunkSearchResultV1
from ..commands.build_embedding_sets import CURRENT_SET, lexical_shard_identity
from ..commands.execute_chunk_step import analyzer_from_policy
from ..dense import dense_shard_identity, float32_values

RRF_K = 60


class _LexicalIndex:
    def __init__(
        self, profile: LexicalProfile, vectors: dict[str, tuple[str, SparseVector]]
    ) -> None:
        self.profile = profile
        self.index = profile.index()
        self.folded = build_folded_index(profile)
        self.vectors = vectors


class SearchChunks:
    def __init__(
        self,
        uow_factory: StoreUnitOfWorkFactory,
        policies: PolicyCatalogPort,
        *,
        dense: DenseEncoderPort | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._policies = policies
        self._dense = dense
        self._lexical_cache: dict[str, _LexicalIndex] = {}
        self._dense_cache: dict[str, dict[str, tuple[str, tuple[float, ...]]]] = {}

    def _pointer(self, organization_id: str, kind: str) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            value = uow.store.get("checkpoints", organization_id, f"{CURRENT_SET}{kind}")
        return value if isinstance(value, dict) else None

    def _descriptor(self, organization_id: str, embedding_set_id: str) -> dict[str, Any]:
        with self._uow_factory() as uow:
            value = uow.store.get(
                "descriptors", organization_id, f"embedding-set:{embedding_set_id}"
            )
        if not isinstance(value, dict):
            raise ValueError("L2-M07-EMBEDDING-SET-NOT-FOUND")
        return dict(value["descriptor"])

    def _lexical(self, organization_id: str, embedding_set_id: str) -> _LexicalIndex:
        cached = self._lexical_cache.get(embedding_set_id)
        if cached is not None:
            return cached
        descriptor = self._descriptor(organization_id, embedding_set_id)
        fingerprint = str(descriptor["profile_fingerprint"])
        with self._uow_factory() as uow:
            row = uow.store.get("descriptors", organization_id, f"lexical-profile:{fingerprint}")
            shards = uow.store.get_many(
                "shards",
                organization_id,
                [
                    lexical_shard_identity(embedding_set_id, item)
                    for item in descriptor["chunk_set_ids"]
                ],
            )
        if not isinstance(row, dict):
            raise ValueError("L2-M07-LEXICAL-PROFILE-NOT-FOUND")
        profile = LexicalProfile(
            analyzer_root=str(row["analyzer_root"]),
            k1=float(row["k1"]),
            b=float(row["b"]),
            document_count=int(row["document_count"]),
            average_length=float(row["average_length"]),
            terms=tuple(row["terms"]),
            document_frequency=tuple(int(item) for item in row["document_frequency"]),
        )
        if profile.fingerprint != fingerprint:
            raise ValueError("PROFILE_FINGERPRINT_MISMATCH")
        vectors: dict[str, tuple[str, SparseVector]] = {}
        size = len(profile.terms)
        for shard in shards.values():
            for chunk_id, pairs in shard["vectors"].items():
                vectors[chunk_id] = (
                    str(shard["chunk_set_id"]),
                    canonicalize_sparse(
                        [(int(index), float(weight)) for index, weight in pairs],
                        vocabulary_size=size,
                    ),
                )
        loaded = _LexicalIndex(profile, vectors)
        self._lexical_cache = {embedding_set_id: loaded}
        return loaded

    def _dense_vectors(
        self, organization_id: str, embedding_set_id: str
    ) -> dict[str, tuple[str, tuple[float, ...]]]:
        cached = self._dense_cache.get(embedding_set_id)
        if cached is not None:
            return cached
        descriptor = self._descriptor(organization_id, embedding_set_id)
        fingerprint = str(descriptor["profile_fingerprint"])
        with self._uow_factory() as uow:
            shards = uow.store.get_many(
                "shards",
                organization_id,
                [dense_shard_identity(fingerprint, item) for item in descriptor["chunk_set_ids"]],
            )
        vectors = {
            chunk_id: (str(shard["aggregate_id"]), float32_values(payload))
            for shard in shards.values()
            for chunk_id, payload in shard["vectors"].items()
        }
        self._dense_cache = {embedding_set_id: vectors}
        return vectors

    def __call__(self, request: ChunkSearchRequestV1) -> ChunkSearchResultV1:
        organization_id = request.organization_id
        lexical_pointer = self._pointer(organization_id, "LEXICAL")
        dense_pointer = self._pointer(organization_id, "DENSE")
        dense_ready = (
            dense_pointer is not None
            and self._dense is not None
            and dense_pointer.get("profile_fingerprint") == self._dense.fingerprint
        )
        available = tuple(
            mode
            for mode, ready in (
                ("LEXICAL", lexical_pointer is not None),
                ("DENSE", dense_ready),
                ("HYBRID", lexical_pointer is not None and dense_ready),
            )
            if ready
        )
        set_ids: list[str] = []
        lexical_ranked: list[tuple[str, str, float]] = []
        dense_ranked: list[tuple[str, str, float]] = []
        matched: dict[str, tuple[str, ...]] = {}
        unknown: tuple[str, ...] = ()
        reason: str | None = None
        wants_lexical = request.mode in {"LEXICAL", "HYBRID"}
        wants_dense = request.mode in {"DENSE", "HYBRID"}
        if wants_lexical:
            if lexical_pointer is None:
                reason = "LEXICAL_INDEX_NOT_BUILT"
            else:
                embedding_set_id = str(lexical_pointer["embedding_set_id"])
                set_ids.append(embedding_set_id)
                index = self._lexical(organization_id, embedding_set_id)
                binding = self._policies.current(organization_id)
                analyzer = analyzer_from_policy(
                    self._policies.document(organization_id, binding.checksum)
                )
                if analyzer.root != index.profile.analyzer_root:
                    reason = "LEXICAL_INDEX_STALE"
                analysed = analyzer.analyze(request.query, query=True)
                vector = query_vector(
                    index.profile, analysed, index=index.index, folded_index=index.folded
                )
                unknown = vector.unknown_terms
                names = {position: term for term, position in index.index.items()}
                for chunk_id, (chunk_set_id, document) in index.vectors.items():
                    value = score(vector.weights, document)
                    if value > 0:
                        lexical_ranked.append((chunk_id, chunk_set_id, value))
                        matched[chunk_id] = tuple(
                            sorted(
                                names[position]
                                for position in document.indices
                                if position in vector.weights
                            )
                        )
                lexical_ranked.sort(key=lambda item: (-item[2], item[0]))
        if wants_dense:
            if not dense_ready or self._dense is None or dense_pointer is None:
                if self._dense is None:
                    reason = reason or "DENSE_PROFILE_NOT_CONFIGURED"
                elif dense_pointer is None:
                    reason = reason or "DENSE_INDEX_NOT_BUILT"
                else:
                    reason = reason or "DENSE_INDEX_STALE"
            else:
                embedding_set_id = str(dense_pointer["embedding_set_id"])
                set_ids.append(embedding_set_id)
                query = tuple(float(value) for value in self._dense.encode_query(request.query))
                norm = math.sqrt(sum(value * value for value in query)) or 1.0
                query = tuple(value / norm for value in query)
                for chunk_id, (chunk_set_id, values) in self._dense_vectors(
                    organization_id, embedding_set_id
                ).items():
                    dense_ranked.append(
                        (
                            chunk_id,
                            chunk_set_id,
                            sum(a * b for a, b in zip(query, values, strict=False)),
                        )
                    )
                dense_ranked.sort(key=lambda item: (-item[2], item[0]))
        hits = self._combine(request, lexical_ranked, dense_ranked, matched)
        return ChunkSearchResultV1(
            organization_id=organization_id,
            query=request.query,
            mode=request.mode,
            available_modes=available,
            embedding_set_ids=tuple(set_ids),  # type: ignore[arg-type]
            hits=hits,
            unknown_terms=unknown[:50],
            reason=reason,
        )

    @staticmethod
    def _combine(
        request: ChunkSearchRequestV1,
        lexical: list[tuple[str, str, float]],
        dense: list[tuple[str, str, float]],
        matched: dict[str, tuple[str, ...]],
    ) -> tuple[ChunkSearchHitV1, ...]:
        lexical_score = {chunk: value for chunk, _, value in lexical}
        dense_score = {chunk: value for chunk, _, value in dense}
        sets = {chunk: chunk_set for chunk, chunk_set, _ in (*lexical, *dense)}
        if request.mode == "HYBRID" and lexical and dense:
            fused: dict[str, float] = {}
            for ranked in (lexical, dense):
                for position, (chunk, _, _) in enumerate(ranked, start=1):
                    fused[chunk] = fused.get(chunk, 0.0) + 1.0 / (RRF_K + position)
            ordered = sorted(fused.items(), key=lambda item: (-item[1], item[0]))
        else:
            source = lexical if request.mode in {"LEXICAL", "HYBRID"} and lexical else dense
            ordered = [(chunk, value) for chunk, _, value in source]
        return tuple(
            ChunkSearchHitV1(
                rank=rank,
                chunk_id=chunk,
                chunk_set_id=sets[chunk],  # type: ignore[arg-type]
                score=round(value, 6),
                lexical_score=None
                if chunk not in lexical_score
                else round(lexical_score[chunk], 6),
                dense_score=None if chunk not in dense_score else round(dense_score[chunk], 6),
                matched_terms=matched.get(chunk, ())[:30],
            )
            for rank, (chunk, value) in enumerate(ordered[: request.limit], start=1)
        )


def search_hit_rows(
    result: ChunkSearchResultV1, load: Callable[[list[str]], dict[str, Any]]
) -> list[dict[str, Any]]:
    """Hits joined with their chunk text projection (for read models)."""
    rows = load([hit.chunk_id for hit in result.hits])
    return [{**hit.model_dump(mode="json"), "chunk": rows.get(hit.chunk_id)} for hit in result.hits]


__all__ = ["RRF_K", "SearchChunks", "search_hit_rows"]
