import pytest

from data_platform.layer2_processing.m07_chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
    EmbeddingResponseItem,
    ItemResultState,
    reconcile_response,
)


def test_unknown_ids_and_wrong_dimension_fail_whole_response() -> None:
    expected = (EmbeddingRequestItem("a", "h", 1, 1),)
    with pytest.raises(ValueError):
        reconcile_response(
            expected,
            (EmbeddingResponseItem("x", ItemResultState.VECTOR, (1.0,)),),
            expected_fingerprint="f",
            actual_fingerprint="f",
            dimension=1,
        )
    with pytest.raises(ValueError):
        reconcile_response(
            expected,
            (EmbeddingResponseItem("a", ItemResultState.VECTOR, (1.0,)),),
            expected_fingerprint="f",
            actual_fingerprint="f",
            dimension=2,
        )
