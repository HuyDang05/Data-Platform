"""Checksum-validating organization-scoped embedding cache."""

from __future__ import annotations

from threading import RLock

from ..domain.canonicalization import cache_key
from ..ports.cache import CacheRecord


def scoped_cache_key(
    *,
    organization_id: str,
    access_partition: str,
    masking_root: str,
    input_hash: str,
    profile_root: str,
) -> str:
    return cache_key(
        organization_id=organization_id,
        access_partition=access_partition,
        masking_root=masking_root,
        input_hash=input_hash,
        profile_root=profile_root,
    )


class InMemoryEmbeddingCache:
    def __init__(self) -> None:
        self._records: dict[str, CacheRecord] = {}
        self._quarantined: dict[str, str] = {}
        self._lock = RLock()

    def lookup(self, cache_key_value: str) -> CacheRecord | None:
        with self._lock:
            if cache_key_value in self._quarantined:
                return None
            return self._records.get(cache_key_value)

    def compare_and_set(self, record: CacheRecord) -> CacheRecord:
        with self._lock:
            return self._records.setdefault(record.cache_key, record)

    def quarantine(self, cache_key_value: str, reason_code: str) -> None:
        with self._lock:
            self._quarantined[cache_key_value] = reason_code
            self._records.pop(cache_key_value, None)

    def evict(self, cache_key_value: str) -> None:
        with self._lock:
            self._records.pop(cache_key_value, None)


__all__ = ["InMemoryEmbeddingCache", "scoped_cache_key"]
