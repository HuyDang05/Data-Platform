"""M07 V2 embedding-set descriptor, row page and exact dense payload contracts."""

from __future__ import annotations

import base64
import math
import struct
from hashlib import sha256
from typing import Literal

from pydantic import Field, model_validator

from .chunks import m07_collection_root, m07_domain_hash
from .common import OrganizationId, Sha256, StrictContractV2, Text

#: Published ordering of the dense collection root (see ``dense_collection_root``).
DENSE_ROOT_PROFILE = "L2-M07-DENSE-ROOT-1"
#: Published ordering of the lexical collection root (see ``lexical_collection_root``).
LEXICAL_ROOT_PROFILE = "L2-M07-LEXICAL-ROOT-1"
DENSE_MEDIA_TYPE: Literal["application/vnd.data-platform.float32-le"] = (
    "application/vnd.data-platform.float32-le"
)
TEXT_MEDIA_TYPE: Literal["text/plain; charset=utf-8"] = "text/plain; charset=utf-8"
DENSE_NORM_TOLERANCE = 1e-4


def dense_row_checksum(chunk_id: str, payload_base64: str) -> str:
    """Owner row checksum: M07 ``dense-row:v1`` over the chunk id and base64 payload."""
    return m07_domain_hash("dense-row:v1", [chunk_id, payload_base64])


def dense_collection_root(ordered_row_checksums: list[str]) -> str:
    """``L2-M07-DENSE-ROOT-1``: row checksums ordered by chunk set id, then chunk id."""
    return m07_collection_root("dense-vectors", ordered_row_checksums)


def lexical_vector_checksum(pairs: list[tuple[int, float]]) -> str:
    """Owner sparse checksum: SHA-256 over ``<I f`` little-endian pairs sorted by term id."""
    ordered = sorted(pairs, key=lambda item: item[0])
    return sha256(
        b"".join(struct.pack("<If", term_id, float(weight)) for term_id, weight in ordered)
    ).hexdigest()


def lexical_collection_root(ordered_vector_checksums: list[str]) -> str:
    """``L2-M07-LEXICAL-ROOT-1``: vector checksums in sealed corpus order."""
    return m07_collection_root("lexical-vectors", ordered_vector_checksums)


def decode_float32_le(payload: bytes, dimension: int) -> tuple[float, ...]:
    if len(payload) != dimension * 4:
        raise ValueError("dense payload length does not match its dimension")
    return struct.unpack(f"<{dimension}f", payload)


def verify_dense_values(values: tuple[float, ...], dimension: int) -> None:
    """Finite values, exact dimension and declared L2 normalization (owner tolerance)."""
    if len(values) != dimension:
        raise ValueError("dense vector dimension mismatch")
    if any(not math.isfinite(value) for value in values):
        raise ValueError("dense vector has a non-finite value")
    if abs(math.sqrt(sum(value * value for value in values)) - 1.0) > DENSE_NORM_TOLERANCE:
        raise ValueError("dense vector is not L2-normalized")


class TermWeightV2(StrictContractV2):
    term_id: int = Field(ge=0)
    weight: float = Field(gt=0, allow_inf_nan=False)


class EmbeddingSetMaterializationV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.embedding-set-materialization.v2"] = (
        "data-platform.l2.m07.embedding-set-materialization.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["EMBEDDING_SET"] = "EMBEDDING_SET"
    organization_id: OrganizationId
    embedding_set_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    kind: Literal["DENSE", "LEXICAL"]
    representation: Literal["DENSE_FLOAT32_L2", "SPARSE_BM25"]
    profile_root: Sha256
    dimension: int = Field(ge=1)
    vector_count: int = Field(ge=0)
    collection_root: Sha256
    root_profile: Text
    profile_id: Text | None = None
    execution_kind: Text | None = None

    @model_validator(mode="after")
    def coherent_kind(self) -> EmbeddingSetMaterializationV2:
        expected = {"DENSE": "DENSE_FLOAT32_L2", "LEXICAL": "SPARSE_BM25"}[self.kind]
        if self.representation != expected:
            raise ValueError("embedding set kind and representation differ")
        profile = {"DENSE": DENSE_ROOT_PROFILE, "LEXICAL": LEXICAL_ROOT_PROFILE}[self.kind]
        if self.root_profile != profile:
            raise ValueError("embedding set root profile is not supported")
        return self


class EmbeddingRowV2(StrictContractV2):
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    chunk_set_id: Text
    profile_root: Sha256
    descriptor_checksum: Sha256 | None = None
    row_checksum: Sha256
    vector_checksum: Sha256
    payload_ref: Text
    nonzero_count: int | None = Field(default=None, ge=0)
    term_weights: tuple[TermWeightV2, ...] | None = Field(default=None, max_length=10_000)

    @model_validator(mode="after")
    def lexical_terms(self) -> EmbeddingRowV2:
        if self.term_weights is not None:
            ids = [item.term_id for item in self.term_weights]
            if ids != sorted(set(ids)):
                raise ValueError("lexical term ids must be unique and ascending")
            if self.nonzero_count != len(ids):
                raise ValueError("lexical nonzero count differs from its term rows")
        return self


class EmbeddingRowPageV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.embedding-row-page.v2"] = (
        "data-platform.l2.m07.embedding-row-page.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["EMBEDDING_ROW_PAGE"] = "EMBEDDING_ROW_PAGE"
    organization_id: OrganizationId
    embedding_set_id: Text
    profile_root: Sha256
    collection_root: Sha256
    page_checksum: Sha256
    items: tuple[EmbeddingRowV2, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)


class MaterializationPayloadV2(StrictContractV2):
    """Exact owner bytes; the checksum is SHA-256 over the decoded bytes."""

    contract: Literal["data-platform.l2.m07.materialization-payload.v2"] = (
        "data-platform.l2.m07.materialization-payload.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["MATERIALIZATION_PAYLOAD"] = "MATERIALIZATION_PAYLOAD"
    organization_id: OrganizationId
    payload_kind: Literal["MASKED_UTF8", "DENSE_FLOAT32_LE"]
    payload_checksum: Sha256
    media_type: Literal["text/plain; charset=utf-8", "application/vnd.data-platform.float32-le"]
    byte_length: int = Field(ge=0, le=4_194_304)
    dimension: int | None = Field(default=None, ge=1)
    payload_base64: str

    @model_validator(mode="after")
    def exact_bytes(self) -> MaterializationPayloadV2:
        raw = self.raw_bytes()
        if len(raw) != self.byte_length:
            raise ValueError("payload byte length mismatch")
        if sha256(raw).hexdigest() != self.payload_checksum:
            raise ValueError("payload checksum mismatch")
        if self.payload_kind == "MASKED_UTF8":
            if self.media_type != TEXT_MEDIA_TYPE or self.dimension is not None:
                raise ValueError("masked text payload has a wrong media type")
            raw.decode("utf-8")
        else:
            if self.media_type != DENSE_MEDIA_TYPE or self.dimension is None:
                raise ValueError("dense payload requires its media type and dimension")
            if len(raw) != self.dimension * 4:
                raise ValueError("dense payload length does not match its dimension")
        return self

    def raw_bytes(self) -> bytes:
        return base64.b64decode(self.payload_base64.encode("ascii"), validate=True)

    def text(self) -> str:
        if self.payload_kind != "MASKED_UTF8":
            raise ValueError("payload is not masked text")
        return self.raw_bytes().decode("utf-8")

    def dense_values(self) -> tuple[float, ...]:
        if self.payload_kind != "DENSE_FLOAT32_LE" or self.dimension is None:
            raise ValueError("payload is not a dense vector")
        return decode_float32_le(self.raw_bytes(), self.dimension)


__all__ = [
    "DENSE_MEDIA_TYPE",
    "DENSE_NORM_TOLERANCE",
    "DENSE_ROOT_PROFILE",
    "LEXICAL_ROOT_PROFILE",
    "TEXT_MEDIA_TYPE",
    "EmbeddingRowPageV2",
    "EmbeddingRowV2",
    "EmbeddingSetMaterializationV2",
    "MaterializationPayloadV2",
    "TermWeightV2",
    "decode_float32_le",
    "dense_collection_root",
    "dense_row_checksum",
    "lexical_collection_root",
    "lexical_vector_checksum",
    "verify_dense_values",
]
