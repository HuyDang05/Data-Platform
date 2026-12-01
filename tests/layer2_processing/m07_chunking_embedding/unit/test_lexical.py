from __future__ import annotations

import math

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.domain.errors import M07DomainError
from data_platform.layer2_processing.m07_chunking_embedding.domain.lexical import (
    IdentifierAliasRule,
    LexicalAnalyzer,
    SynonymGroup,
    build_profile,
    canonicalize_sparse,
    document_vector,
    fold,
    query_vector,
    score,
)
from data_platform.layer2_processing.m07_chunking_embedding.domain.policies import (
    EmbeddingProfile,
    ExecutionKind,
    satisfies_real_gate,
)

ANALYZER = LexicalAnalyzer(
    synonyms=(SynonymGroup("size_exchange", ("đổi size", "đổi cỡ")),),
    aliases=(IdentifierAliasRule(r"(?P<prefix>qh-(?:ord|tkt))-\d{4}-(?P<number>\d+)", 7),),
)


@pytest.mark.unit
def test_identifiers_are_kept_whole_with_pinned_aliases() -> None:
    terms = ANALYZER.analyze("Đơn QH-ORD-2026-000097 của khách QH-CUST-000026").terms
    assert terms["id:qh-ord-2026-000097"] == 1
    assert terms["id:qh-ord-0000097"] == 1
    assert terms["id:qh-cust-000026"] == 1
    assert "w:qh" not in terms


@pytest.mark.unit
def test_synonym_concepts_match_exact_and_accent_free_queries() -> None:
    assert ANALYZER.analyze("khách muốn đổi cỡ").terms["syn:size_exchange"] == 1
    assert ANALYZER.analyze("doi size", query=True).terms["syn:size_exchange"] == 1
    # Documents are matched exactly: folding happens only on the query side.
    assert "syn:size_exchange" not in ANALYZER.analyze("đối cố").terms
    assert fold("Đổi cỡ") == "Doi co"


@pytest.mark.unit
def test_sparse_vectors_reject_invalid_rows() -> None:
    valid = canonicalize_sparse({3: 0.5, 1: 1.25}, vocabulary_size=4)
    assert valid.indices == (1, 3)
    for pairs in (
        [(1, 0.5), (1, 0.7)],  # duplicate term id
        [(4, 0.5)],  # out of vocabulary
        [(0, -1.0)],  # non-positive weight
        [(0, math.nan)],  # non-finite weight
    ):
        with pytest.raises(M07DomainError):
            canonicalize_sparse(pairs, vocabulary_size=4)


@pytest.mark.unit
def test_profile_fingerprint_and_vectors_are_deterministic() -> None:
    documents = [
        ANALYZER.analyze("khách muốn đổi cỡ áo"),
        ANALYZER.analyze("đối soát tiền thu hộ"),
        ANALYZER.analyze("khách hỏi về tiền hoàn"),
    ]
    first = build_profile(ANALYZER.root, documents)
    second = build_profile(ANALYZER.root, list(documents))
    assert first.fingerprint == second.fingerprint
    assert [document_vector(first, item).checksum for item in documents] == [
        document_vector(second, item).checksum for item in documents
    ]
    changed = build_profile(ANALYZER.root, documents[:2])
    assert changed.fingerprint != first.fingerprint
    query = query_vector(first, ANALYZER.analyze("doi size", query=True))
    scores = [score(query.weights, document_vector(first, item)) for item in documents]
    assert scores[0] > 0 and scores[0] == max(scores)


@pytest.mark.unit
def test_lexical_is_a_deterministic_kind_that_passes_the_real_gate() -> None:
    assert satisfies_real_gate("LEXICAL") and satisfies_real_gate("REAL_MODEL")
    assert not satisfies_real_gate("TEST_FAKE")
    assert not satisfies_real_gate("DEVELOPMENT_LOCAL")
    profile = EmbeddingProfile(
        profile_root="p",
        provider_id="m07-lexical",
        model_id="bm25",
        tokenizer_root="t",
        dimension=10,
        model_token_limit=700,
        fingerprint="f",
        execution_kind=ExecutionKind.LEXICAL,
    )
    profile.require_real()
