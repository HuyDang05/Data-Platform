import pytest

from data_platform.layer4_access.m04_semantic_retriever.application.ports import (
    PreparedDenseQuery,
    PreparedLexicalQuery,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import TermWeight, VersionRef
from tests.layer4_access.support.semantic_retriever_support import (
    ANALYZER,
    PREPROCESSING,
    PROFILE,
    VOCAB,
    B,
    P,
)

PRODUCER = VersionRef("producer", "1.0", P)


def test_lexical_terms_are_positive_unique_and_sorted() -> None:
    prepared = PreparedLexicalQuery(
        PRODUCER,
        ANALYZER,
        VOCAB,
        PROFILE,
        B,
        (TermWeight(1, 2.0), TermWeight(5, 0.25)),
    )
    assert [item.term_id for item in prepared.weights] == [1, 5]
    with pytest.raises(ValueError):
        PreparedLexicalQuery(
            PRODUCER,
            ANALYZER,
            VOCAB,
            PROFILE,
            B,
            (TermWeight(5, 1.0), TermWeight(1, 1.0)),
        )


def test_dense_query_requires_exact_1024_finite_l2_values() -> None:
    values = (1.0,) + (0.0,) * 1023
    prepared = PreparedDenseQuery(
        PRODUCER,
        "BAAI/bge-m3",
        "locked",
        PREPROCESSING,
        PROFILE,
        B,
        values,
    )
    assert len(prepared.values) == 1024
    with pytest.raises(ValueError):
        PreparedDenseQuery(
            PRODUCER,
            "BAAI/bge-m3",
            "locked",
            PREPROCESSING,
            PROFILE,
            B,
            (1.0,) * 10,
        )
    with pytest.raises(ValueError):
        PreparedDenseQuery(
            PRODUCER,
            "BAAI/bge-m3",
            "locked",
            PREPROCESSING,
            PROFILE,
            B,
            (float("nan"),) + (0.0,) * 1023,
        )
