"""Canonical identity rules for chunks, artifacts, caches and collections."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, is_dataclass
from enum import Enum
from hashlib import sha256
from typing import Any


def _canonical(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _canonical(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [_canonical(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_canonical(item) for item in value), key=_json_bytes)
    if isinstance(value, bytes):
        return {"$bytes_sha256": sha256(value).hexdigest(), "$length": len(value)}
    if isinstance(value, float):
        if not value.is_integer():
            return format(value, ".17g")
        return int(value)
    return value


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def canonical_json_bytes(value: Any) -> bytes:
    return _json_bytes(_canonical(value))


def domain_hash(domain: str, value: Any) -> str:
    if not domain or "\x00" in domain:
        raise ValueError("hash domain must be non-empty and contain no NUL")
    digest = sha256()
    digest.update(b"data-platform:l2:m07\x00")
    digest.update(domain.encode("ascii"))
    digest.update(b"\x00")
    digest.update(canonical_json_bytes(value))
    return digest.hexdigest()


def chunk_key(
    *,
    organization_id: str,
    partition_key: str,
    local_anchor: str,
    primary_span_checksums: Iterable[str],
    policy_root: str,
) -> str:
    return domain_hash(
        "chunk-key:v1",
        {
            "organization_id": organization_id,
            "partition_key": partition_key,
            "local_anchor": local_anchor,
            "primary_span_checksums": tuple(primary_span_checksums),
            "policy_root": policy_root,
        },
    )


def artifact_id(
    *,
    chunk_key_value: str,
    source_version_roots: Iterable[str],
    text_checksum: str,
    citation_root: str,
) -> str:
    return domain_hash(
        "chunk-artifact:v1",
        {
            "chunk_key": chunk_key_value,
            "source_version_roots": tuple(source_version_roots),
            "text_checksum": text_checksum,
            "citation_root": citation_root,
        },
    )


def cache_key(
    *,
    organization_id: str,
    access_partition: str,
    masking_root: str,
    input_hash: str,
    profile_root: str,
) -> str:
    return domain_hash("embedding-cache:v1", locals())


def collection_root(domain: str, ordered_checksums: Iterable[str]) -> str:
    return domain_hash(f"collection:{domain}:v1", tuple(ordered_checksums))


__all__ = [
    "artifact_id",
    "cache_key",
    "canonical_json_bytes",
    "chunk_key",
    "collection_root",
    "domain_hash",
]
