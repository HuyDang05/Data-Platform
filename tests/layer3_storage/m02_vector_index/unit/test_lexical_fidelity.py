from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from data_platform.layer3_storage.m02_vector_index.domain import (
    ChunkKey,
    IntegrityConflict,
    LexicalProfile,
    LexicalVector,
    ProfileMismatch,
    VocabularyTerm,
    sparse_vector_checksum,
)
from data_platform.layer3_storage.m02_vector_index.domain.lexical import term_checksum
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    EMBEDDING_PROFILES,
    LEXICAL_TERM_WEIGHTS,
    VOCABULARY_TERMS,
)
from tests.layer3_storage.support.vector_index_support import ORG, build_pipeline

PROFILE = LexicalProfile("a" * 64, "b" * 64, "c" * 64, "d" * 64, 1.2, 0.75, 10, 12.5, 5)


def _vector(pairs: tuple[tuple[int, float], ...], **overrides: object) -> LexicalVector:
    data: dict[str, object] = {
        "chunk": ChunkKey("org-a", "c-1", 1),
        "profile_root": PROFILE.profile_root,
        "vocabulary_root": PROFILE.vocabulary_root,
        "ordinal": 0,
        "vector_checksum": sparse_vector_checksum(pairs),
        "pairs": pairs,
    }
    data.update(overrides)
    return LexicalVector(**data)  # type: ignore[arg-type]


@pytest.mark.unit
def test_term_ids_weights_and_roots_are_bound_exactly() -> None:
    _vector(((0, 1.5), (3, 0.25))).validate(PROFILE)
    for bad in (
        ((3, 1.0), (0, 1.0)),
        ((0, 1.0), (0, 2.0)),
        ((5, 1.0),),
        ((1, float("nan")),),
        ((1, -1.0),),
    ):
        with pytest.raises(IntegrityConflict):
            _vector(bad).validate(PROFILE)
    with pytest.raises(IntegrityConflict):
        _vector(((0, 1.5),), vector_checksum=sparse_vector_checksum(((0, 1.25),))).validate(PROFILE)
    with pytest.raises(ProfileMismatch):
        _vector(((0, 1.5),), vocabulary_root="e" * 64).validate(PROFILE)
    term = VocabularyTerm(PROFILE.profile_root, PROFILE.vocabulary_root, 2, "w:x", 3, "0" * 64)
    with pytest.raises(IntegrityConflict):
        term.validate(PROFILE)
    VocabularyTerm(
        PROFILE.profile_root, PROFILE.vocabulary_root, 2, "w:x", 3, term_checksum(2, "w:x", 3)
    ).validate(PROFILE)
    with pytest.raises(ProfileMismatch):
        LexicalProfile("a" * 64, "b" * 64, "c" * 64, "d" * 64, 9.0, 0.75, 10, 12.5, 5)


@pytest.mark.unit
def test_materialized_vocabulary_constants_and_weights_equal_m07_output() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    store = pipeline.run.uow.store
    owner = store.get("descriptors", ORG, f"lexical-profile:{pipeline.lexical_profile}")
    with pipeline.sessions() as session:
        profile = (
            session.execute(
                select(EMBEDDING_PROFILES).where(
                    EMBEDDING_PROFILES.c.profile_root == pipeline.lexical_profile
                )
            )
            .mappings()
            .one()
        )
        terms = session.execute(
            select(
                VOCABULARY_TERMS.c.term_id,
                VOCABULARY_TERMS.c.token,
                VOCABULARY_TERMS.c.document_frequency,
            ).order_by(VOCABULARY_TERMS.c.term_id)
        ).all()
        weights = session.execute(
            select(
                LEXICAL_TERM_WEIGHTS.c.chunk_id,
                LEXICAL_TERM_WEIGHTS.c.term_id,
                LEXICAL_TERM_WEIGHTS.c.weight,
            )
        ).all()
    assert (profile["k1"], profile["b"], profile["document_count"], profile["average_length"]) == (
        owner["k1"],
        owner["b"],
        owner["document_count"],
        owner["average_length"],
    )
    assert [row.token for row in terms] == owner["terms"]
    assert [row.document_frequency for row in terms] == owner["document_frequency"]
    shard_pairs = {
        (chunk_id, int(term), float(weight))
        for (_, key), shard in store.collections["shards"].items()
        if key.startswith("lexical:")
        for chunk_id, pairs in shard["vectors"].items()
        for term, weight in pairs
    }
    assert {(row.chunk_id, row.term_id, row.weight) for row in weights} == shard_pairs


@pytest.mark.unit
def test_m02_source_never_tokenizes_or_recomputes_bm25() -> None:
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer3_storage/m02_vector_index").rglob("*.py")
    ).lower()
    for forbidden in ("analyze(", "build_profile", "math.log", "idf(", "query_vector(", "tokeniz("):
        assert forbidden not in source, forbidden
