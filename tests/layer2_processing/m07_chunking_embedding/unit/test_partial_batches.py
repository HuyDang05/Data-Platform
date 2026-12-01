from data_platform.layer2_processing.m07_chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
    EmbeddingResponseItem,
    ItemResultState,
    reconcile_response,
)


def test_valid_partial_retries_only_missing_and_transient() -> None:
    expected = (
        EmbeddingRequestItem("a", "1", 1, 1),
        EmbeddingRequestItem("b", "2", 1, 1),
        EmbeddingRequestItem("c", "3", 1, 1),
    )
    response = (
        EmbeddingResponseItem("a", ItemResultState.VECTOR, (1.0, 0.0)),
        EmbeddingResponseItem("b", ItemResultState.TRANSIENT_FAILURE, error_code="BUSY"),
    )
    result = reconcile_response(
        expected, response, expected_fingerprint="f", actual_fingerprint="f", dimension=2
    )
    assert result.retry_item_ids == ("b", "c")
    assert tuple(item.item_id for item in result.successful) == ("a",)
