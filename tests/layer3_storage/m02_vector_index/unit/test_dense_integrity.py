from __future__ import annotations

import math
import struct
from collections.abc import Callable

import pytest

from data_platform.layer3_storage.m02_vector_index.domain import (
    ChunkKey,
    DenseProfile,
    DenseRow,
    DimensionMismatch,
    IntegrityConflict,
    NonFiniteVector,
    ProfileMismatch,
    dense_vector_checksum,
)
from tests.layer3_storage.support.vector_index_support import build_pipeline

PROFILE = DenseProfile("d" * 64)


def _values(seed: int = 3) -> tuple[float, ...]:
    raw = [((index * seed) % 17) + 1.0 for index in range(1024)]
    norm = math.sqrt(sum(value * value for value in raw))
    packed = struct.pack("<1024f", *(value / norm for value in raw))
    return struct.unpack("<1024f", packed)


def _row(values: tuple[float, ...], **overrides: object) -> DenseRow:
    data: dict[str, object] = {
        "chunk": ChunkKey("org-a", "c-1", 1),
        "profile_root": PROFILE.profile_root,
        "ordinal": 0,
        "row_checksum": "r" * 0 + "e" * 64,
        "vector_checksum": dense_vector_checksum(values),
        "values": values,
    }
    data.update(overrides)
    return DenseRow(**data)  # type: ignore[arg-type]


@pytest.mark.unit
def test_valid_float32_unit_vector_passes() -> None:
    _row(_values()).validate(PROFILE)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("mutate", "error"),
    [
        (lambda v: v[:-1], DimensionMismatch),
        (lambda v: (*v[:-1], float("nan")), NonFiniteVector),
        (lambda v: (*v[:-1], float("inf")), NonFiniteVector),
        (lambda v: tuple(value * 2 for value in v), NonFiniteVector),
    ],
)
def test_dimension_finite_and_norm_violations_fail(
    mutate: Callable[[tuple[float, ...]], tuple[float, ...]], error: type[Exception]
) -> None:
    values = _values()
    with pytest.raises(error):
        _row(mutate(values)).validate(PROFILE)


@pytest.mark.unit
def test_one_byte_corruption_profile_and_checksum_mismatch_fail() -> None:
    values = _values()
    payload = bytearray(struct.pack("<1024f", *values))
    payload[100] ^= 0x01
    corrupted = struct.unpack("<1024f", bytes(payload))
    with pytest.raises(IntegrityConflict):
        _row(corrupted, vector_checksum=dense_vector_checksum(values)).validate(PROFILE)
    with pytest.raises(ProfileMismatch):
        _row(values, profile_root="e" * 64).validate(PROFILE)
    with pytest.raises(ProfileMismatch):
        DenseProfile("d" * 64, dimension=768)


@pytest.mark.unit
def test_corrupt_dense_page_is_failed_integrity_and_never_verified() -> None:
    pipeline = build_pipeline()
    for task in pipeline.tasks("manifest-1", 1, embeddings=False):
        pipeline.vector.materializer.run(task)  # type: ignore[union-attr]
    dense_task = pipeline.tasks("manifest-1", 1)[-1]
    source = pipeline.vector.materializer._pages  # type: ignore[union-attr]
    page = next(source.pages(dense_task.route()))
    items = list(page.items)
    dense = items[1]
    items[1] = dense.model_copy(update={"values": (*dense.values[:-1], dense.values[-1] + 0.01)})
    result = pipeline.vector.write.write(page.model_copy(update={"items": tuple(items)}))
    assert result.status == "FAILED" and result.error is not None
    assert result.error.code in {"L3-M02-INTEGRITY-CONFLICT", "L3-M02-NONFINITE-VECTOR"}
    assert result.artifact_state == "FAILED_INTEGRITY"
    applied = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert applied.status == "FAILED" and applied.error.code == "L3-M02-MANIFEST-NOT-VERIFIED"
