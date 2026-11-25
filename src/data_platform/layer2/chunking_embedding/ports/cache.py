"""Tenant/access/masking/profile scoped cache port."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CacheRecord:
    cache_key: str
    payload_ref: str
    payload_checksum: str
    row_checksum: str
    dimension: int
    profile_fingerprint: str


__all__ = ["CacheRecord"]
