from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.cache import (
    InMemoryEmbeddingCache,
)
from data_platform.layer2_processing.m07_chunking_embedding.ports.cache import CacheRecord


def test_cache_cas_winner_and_quarantine_to_miss() -> None:
    cache = InMemoryEmbeddingCache()
    first = CacheRecord("k", "p", "a", "b", 2, "f")
    second = CacheRecord("k", "q", "c", "d", 2, "f")
    assert cache.compare_and_set(first) == first
    assert cache.compare_and_set(second) == first
    cache.quarantine("k", "CACHE_CORRUPT")
    assert cache.lookup("k") is None
