"""DRAFT ``VectorWritePortV1``: one bounded, idempotent materialization page."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Protocol

from pydantic import Field, JsonValue, field_validator, model_validator

from .common import (
    DENSE_DIMENSION,
    Classification,
    GroupKind,
    NonEmptyString,
    OrganizationId,
    ReferenceValidationReceiptV1,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
)


class VectorChunkItemV1(StrictContract):
    """Post-mask chunk text with its exact citation/evidence binding (M07 owner checksums)."""

    item_type: Literal["CHUNK"] = "CHUNK"
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    chunk_checksum: Sha256
    chunk_set_id: Text
    ordinal: int = Field(ge=0)
    asset_id: Text | None = None
    document_id: Text | None = None
    document_type: Text | None = None
    text_masked: str = Field(max_length=200_000)
    text_checksum: Sha256
    citation_map_id: Text
    citation_map_version: int = Field(ge=1)
    citation_checksum: Sha256
    citation_map: dict[str, JsonValue] = Field(default_factory=dict)
    classification: Classification
    evidence_reference_ids: tuple[Text, ...] = Field(min_length=1)
    source_reference_ids: tuple[Text, ...] = Field(min_length=1)

    @field_validator("evidence_reference_ids", "source_reference_ids")
    @classmethod
    def unique_references(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("reference ids must be unique")
        return values


class EmbeddingProfileItemV1(StrictContract):
    item_type: Literal["EMBEDDING_PROFILE"] = "EMBEDDING_PROFILE"
    profile_id: Text
    profile_root: Sha256
    kind: Literal["DENSE", "LEXICAL"]
    representation: Literal["DENSE_FLOAT32_L2", "SPARSE_BM25"]
    dimension: int = Field(ge=1)
    model_id: Text | None = None
    model_revision: Text | None = None
    execution_kind: Text | None = None
    #: Owner roots are carried only when M07 publishes them; M02 never fabricates one.
    tokenizer_root: Sha256 | None = None
    preprocessing_root: Sha256 | None = None
    masking_root: Sha256 | None = None
    analyzer_root: Sha256 | None = None
    vocabulary_root: Sha256 | None = None
    corpus_constants_root: Sha256 | None = None
    k1: float | None = None
    b: float | None = None
    document_count: int | None = Field(default=None, ge=1)
    average_length: float | None = None
    profile_checksum: Sha256

    @model_validator(mode="after")
    def complete_profile(self) -> EmbeddingProfileItemV1:
        expected = {"DENSE": "DENSE_FLOAT32_L2", "LEXICAL": "SPARSE_BM25"}[self.kind]
        if self.representation != expected:
            raise ValueError("profile kind and representation differ")
        lexical = (
            self.analyzer_root,
            self.vocabulary_root,
            self.corpus_constants_root,
            self.k1,
            self.b,
            self.document_count,
            self.average_length,
        )
        if self.kind == "LEXICAL" and any(value is None for value in lexical):
            raise ValueError("lexical profile requires every pinned corpus field")
        if self.kind == "DENSE" and any(value is not None for value in lexical):
            raise ValueError("dense profile cannot carry lexical corpus fields")
        return self


class DenseVectorItemV1(StrictContract):
    item_type: Literal["DENSE_VECTOR"] = "DENSE_VECTOR"
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    ordinal: int = Field(ge=0)
    profile_root: Sha256
    descriptor_checksum: Sha256 | None = None
    row_checksum: Sha256
    vector_checksum: Sha256
    dimension: Literal[1024] = 1024
    dtype: Literal["FLOAT32_LE"] = "FLOAT32_LE"
    normalization: Literal["L2"] = "L2"
    distance_metric: Literal["COSINE"] = "COSINE"
    values: tuple[float, ...] = Field(min_length=DENSE_DIMENSION, max_length=DENSE_DIMENSION)


class TermWeightV1(StrictContract):
    term_id: int = Field(ge=0)
    weight: float


class LexicalVectorItemV1(StrictContract):
    item_type: Literal["LEXICAL_VECTOR"] = "LEXICAL_VECTOR"
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    ordinal: int = Field(ge=0)
    profile_root: Sha256
    vocabulary_root: Sha256
    vector_checksum: Sha256
    dimension: int = Field(ge=1)
    weights: tuple[TermWeightV1, ...] = Field(max_length=10_000)


class VocabularyTermItemV1(StrictContract):
    item_type: Literal["VOCABULARY_TERM"] = "VOCABULARY_TERM"
    profile_root: Sha256
    vocabulary_root: Sha256
    term_id: int = Field(ge=0)
    token: str = Field(min_length=1, max_length=512)
    document_frequency: int = Field(ge=0)
    term_checksum: Sha256


type VectorItemV1 = Annotated[
    VectorChunkItemV1
    | EmbeddingProfileItemV1
    | DenseVectorItemV1
    | LexicalVectorItemV1
    | VocabularyTermItemV1,
    Field(discriminator="item_type"),
]


class VectorWriteRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-write.v1"] = (
        "data-platform.l3.m02.vector-write.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["WRITE_VECTOR_PAGE"] = "WRITE_VECTOR_PAGE"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    scope_key: NonEmptyString
    group_kind: GroupKind
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    producer_module: Literal["L2-M07"] = "L2-M07"
    collection_root: Sha256
    profile_root: Sha256 | None = None
    artifact_item_count: int = Field(ge=1)
    page_key: NonEmptyString
    page_number: int = Field(ge=1)
    page_checksum: Sha256
    root_profile: Literal["L3-M02-VECTOR-ROOT-1"] = "L3-M02-VECTOR-ROOT-1"
    expected_item_count: int = Field(ge=1, le=500)
    idempotency_key: str = Field(min_length=16, max_length=512)
    reference_validation_receipt: ReferenceValidationReceiptV1
    items: tuple[VectorItemV1, ...] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def bounded_and_coherent(self) -> VectorWriteRequestV1:
        if self.expected_item_count != len(self.items):
            raise ValueError("expected_item_count must equal items length")
        kinds = {item.item_type for item in self.items}
        if self.group_kind == "CHUNK_SETS":
            if kinds != {"CHUNK"} or self.profile_root is not None:
                raise ValueError("CHUNK_SETS pages carry only chunk items and no profile")
        elif "CHUNK" in kinds or self.profile_root is None:
            raise ValueError("EMBEDDING_SETS pages require a profile and carry no chunks")
        return self


WriteErrorCode = Literal[
    "L3-M02-INTEGRITY-CONFLICT",
    "L3-M02-TENANT-MISMATCH",
    "L3-M02-REFERENCE-GAP",
    "L3-M02-PROFILE-MISMATCH",
    "L3-M02-DIMENSION-MISMATCH",
    "L3-M02-NONFINITE-VECTOR",
    "L3-M02-INCOMPLETE-SET",
    "L3-M02-RETRYABLE-STORE",
]


class VectorWriteErrorV1(SafeErrorV1):
    code: WriteErrorCode


class VectorWriteResultV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-write-result.v1"] = (
        "data-platform.l3.m02.vector-write-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["VECTOR_PAGE_WRITE_RESULT"] = "VECTOR_PAGE_WRITE_RESULT"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    page_key: NonEmptyString
    status: Literal["COMMITTED", "UNCHANGED", "FAILED"]
    accepted_count: int = Field(ge=0, le=500)
    inserted_count: int = Field(ge=0, le=500)
    unchanged_count: int = Field(ge=0, le=500)
    rejected_count: int = Field(ge=0, le=500)
    item_root: Sha256
    page_checksum: Sha256
    root_profile: Literal["L3-M02-VECTOR-ROOT-1"] = "L3-M02-VECTOR-ROOT-1"
    artifact_state: Literal["MATERIALIZING", "VERIFIED", "FAILED_INTEGRITY"] = "MATERIALIZING"
    next_cursor: str | None = Field(default=None, max_length=4096)
    error: VectorWriteErrorV1 | None = None
    committed_at: datetime

    @model_validator(mode="after")
    def counts_reconcile(self) -> VectorWriteResultV1:
        if self.accepted_count != self.inserted_count + self.unchanged_count:
            raise ValueError("accepted count must equal inserted + unchanged")
        if (self.status == "FAILED") != (self.error is not None):
            raise ValueError("only FAILED results carry an error")
        return self


class VectorWritePortV1(Protocol):
    def write(self, request: VectorWriteRequestV1) -> VectorWriteResultV1: ...


__all__ = [
    "DenseVectorItemV1",
    "EmbeddingProfileItemV1",
    "LexicalVectorItemV1",
    "TermWeightV1",
    "VectorChunkItemV1",
    "VectorItemV1",
    "VectorWriteErrorV1",
    "VectorWritePortV1",
    "VectorWriteRequestV1",
    "VectorWriteResultV1",
    "VocabularyTermItemV1",
    "WriteErrorCode",
]
