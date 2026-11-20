"""Dense row invariants: 1024 finite float32 values, L2 norm, owner checksum, profile (BR01)."""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from hashlib import sha256

from .errors import DimensionMismatch, IntegrityConflict, NonFiniteVector, ProfileMismatch
from .identities import ChunkKey, is_sha256

DENSE_DIMENSION = 1024
NORM_TOLERANCE = 1e-4


def float32_payload(values: tuple[float, ...]) -> bytes:
    return struct.pack(f"<{len(values)}f", *values)


def dense_vector_checksum(values: tuple[float, ...]) -> str:
    """SHA-256 over the float32 little-endian bytes (the M07 owner vector checksum)."""
    return sha256(float32_payload(values)).hexdigest()


def validate_dense_values(values: tuple[float, ...], dimension: int = DENSE_DIMENSION) -> None:
    if len(values) != dimension:
        raise DimensionMismatch()
    if any(not math.isfinite(value) for value in values):
        raise NonFiniteVector()
    if abs(math.sqrt(sum(value * value for value in values)) - 1.0) > NORM_TOLERANCE:
        raise NonFiniteVector("vector is not L2-normalized within tolerance")


@dataclass(frozen=True, slots=True)
class DenseProfile:
    profile_root: str
    dimension: int = DENSE_DIMENSION
    dtype: str = "FLOAT32_LE"
    distance_metric: str = "COSINE"
    normalization: str = "L2"

    def __post_init__(self) -> None:
        if not is_sha256(self.profile_root):
            raise ProfileMismatch()
        if (self.dimension, self.dtype, self.distance_metric, self.normalization) != (
            DENSE_DIMENSION,
            "FLOAT32_LE",
            "COSINE",
            "L2",
        ):
            raise ProfileMismatch("only 1024-D float32 L2/cosine dense profiles are accepted")


@dataclass(frozen=True, slots=True)
class DenseRow:
    chunk: ChunkKey
    profile_root: str
    ordinal: int
    row_checksum: str
    vector_checksum: str
    values: tuple[float, ...]

    def validate(self, profile: DenseProfile) -> None:
        if self.profile_root != profile.profile_root:
            raise ProfileMismatch()
        if not is_sha256(self.row_checksum) or self.ordinal < 0:
            raise IntegrityConflict("dense row checksum/ordinal is invalid")
        validate_dense_values(self.values, profile.dimension)
        if dense_vector_checksum(self.values) != self.vector_checksum:
            raise IntegrityConflict("dense vector bytes differ from the owner checksum")


__all__ = [
    "DENSE_DIMENSION",
    "NORM_TOLERANCE",
    "DenseProfile",
    "DenseRow",
    "dense_vector_checksum",
    "float32_payload",
    "validate_dense_values",
]
