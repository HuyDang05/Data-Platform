"""Canonical vector shard references."""

from typing import Literal

from pydantic import Field

from .common import ExactRefV1, Sha256, StrictContract


class VectorRowBindingV1(StrictContract):
    item_id: str = Field(min_length=1, max_length=128)
    descriptor_ref: ExactRefV1
    input_hash: Sha256
    row_index: int = Field(ge=0, le=255)
    row_checksum: Sha256


class VectorShardReferenceV1(StrictContract):
    contract: Literal["data-platform.l2.m07.vector-shard-reference.v1"] = (
        "data-platform.l2.m07.vector-shard-reference.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    catalog_artifact_id: str = Field(min_length=1, max_length=128)
    shard_id: str = Field(min_length=1, max_length=128)
    profile_root: Sha256
    row_count: int = Field(ge=1, le=256)
    dimension: int = Field(gt=0)
    dtype: Literal["FLOAT32_LE"] = "FLOAT32_LE"
    byte_size: int = Field(gt=0, le=4 * 1024 * 1024)
    matrix_checksum: Sha256
    sidecar_ref: str = Field(min_length=1, max_length=1024)
    sidecar_checksum: Sha256
    receipt_ref: ExactRefV1


__all__ = ["VectorRowBindingV1", "VectorShardReferenceV1"]
