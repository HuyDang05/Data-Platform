"""Tenant/access/masking/profile scoped cache port."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CacheRecord:
    cache_key: str
    payload_ref: str
    payload_checksum: str
    row_checksum: str
    dimension: int
    profile_fingerprint: str


class EmbeddingCachePort(Protocol):
    def lookup(self, cache_key: str) -> CacheRecord | None: ...
    def compare_and_set(self, record: CacheRecord) -> CacheRecord: ...
    def quarantine(self, cache_key: str, reason_code: str) -> None: ...
    def evict(self, cache_key: str) -> None: ...


__all__ = ["CacheRecord", "EmbeddingCachePort"]
