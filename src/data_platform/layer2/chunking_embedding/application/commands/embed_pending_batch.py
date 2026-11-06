"""Cache-aware, quota-bounded embedding batch formation."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.embeddings import EmbeddingRequestItem, form_batch
from ...ports.cache import CacheRecord, EmbeddingCachePort
from ...ports.runtime import QuotaPort


@dataclass(frozen=True, slots=True)
class BatchPlan:
    cache_hits: tuple[CacheRecord, ...]
    dispatch_items: tuple[EmbeddingRequestItem, ...]


def embed_pending_batch(
    items: tuple[tuple[str, EmbeddingRequestItem], ...],
    *,
    cache: EmbeddingCachePort,
    quota: QuotaPort,
    organization_id: str,
    max_items: int,
    max_tokens: int,
    max_bytes: int,
) -> BatchPlan:
    hits: list[CacheRecord] = []
    misses: list[EmbeddingRequestItem] = []
    for key, item in items:
        cached = cache.lookup(key)
        if cached is None:
            misses.append(item)
        else:
            hits.append(cached)
    batch = form_batch(
        tuple(misses), max_items=max_items, max_tokens=max_tokens, max_bytes=max_bytes
    )
    if batch and not quota.reserve(
        organization_id,
        items=len(batch),
        tokens=sum(item.token_count for item in batch),
        bytes_count=sum(item.byte_count for item in batch),
    ):
        return BatchPlan(tuple(hits), ())
    return BatchPlan(tuple(hits), batch)


__all__ = ["BatchPlan", "embed_pending_batch"]
