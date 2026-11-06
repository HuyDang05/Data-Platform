"""Canonical float32 little-endian vector representation."""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from hashlib import sha256

from .errors import M07DomainError, M07ErrorCode


@dataclass(frozen=True, slots=True)
class CanonicalVector:
    values: tuple[float, ...]
    payload: bytes
    checksum: str


def canonicalize_vector(
    values: tuple[float, ...], dimension: int, *, norm_tolerance: float = 1e-4
) -> CanonicalVector:
    if len(values) != dimension:
        raise M07DomainError(M07ErrorCode.DIMENSION_MISMATCH)
    if not values or any(not math.isfinite(value) for value in values):
        raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
    norm = math.sqrt(sum(value * value for value in values))
    if norm <= 1e-12:
        raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
    normalized = tuple(value / norm for value in values)
    payload = struct.pack(f"<{dimension}f", *normalized)
    stored = struct.unpack(f"<{dimension}f", payload)
    stored_norm = math.sqrt(sum(value * value for value in stored))
    if abs(stored_norm - 1.0) > norm_tolerance:
        raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
    return CanonicalVector(tuple(stored), payload, sha256(payload).hexdigest())


def encode_shard(
    rows: tuple[tuple[str, CanonicalVector], ...],
) -> tuple[bytes, tuple[tuple[str, int, str], ...]]:
    ordered = sorted(rows, key=lambda item: item[0])
    if len(ordered) > 256:
        raise ValueError("vector shard is limited to 256 rows")
    payload = b"".join(vector.payload for _, vector in ordered)
    if len(payload) > 4 * 1024 * 1024:
        raise ValueError("vector shard is limited to 4 MiB")
    sidecar = tuple(
        (item_id, index, vector.checksum) for index, (item_id, vector) in enumerate(ordered)
    )
    return payload, sidecar


__all__ = ["CanonicalVector", "canonicalize_vector", "encode_shard"]
