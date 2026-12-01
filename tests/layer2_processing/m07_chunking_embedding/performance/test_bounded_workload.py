from data_platform.layer2_processing.m07_chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
    form_batch,
)


def test_batches_are_bounded_by_items_tokens_and_bytes() -> None:
    items = tuple(EmbeddingRequestItem(str(i), "h", 10, 20) for i in range(100))
    batch = form_batch(items, max_items=32, max_tokens=100, max_bytes=1000)
    assert len(batch) == 10
    assert sum(item.token_count for item in batch) <= 100
