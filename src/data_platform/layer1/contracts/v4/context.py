"""v4 retrieve-context contracts. Classification fields are forbidden."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer1.contracts.v4.common import StrictLayer1V4Contract
from data_platform.layer1.domain.document_index import DocumentRole

_SHA256_PATTERN = r"^[a-f0-9]{64}$"

TermOrigin = Literal[
    "USER",
    "ASSET_NAME",
    "FQN",
    "FIELD",
    "PATH",
    "OPERATION_ID",
    "ALIAS",
    "GLOSSARY",
    "NORMALIZED",
    "PARENT_ASSET",
]
RetrievalMethodName = Literal["HYBRID", "LEXICAL_ONLY"]
ResultStatusName = Literal["SUCCEEDED", "NO_RESULT", "PARTIAL", "ACCESS_FILTERED", "FAILED"]
EvidenceQualityName = Literal["NATIVE_TEXT", "OCR", "OCR_LOW_CONFIDENCE"]
RetrievalWarningName = Literal[
    "SEMANTIC_INDEX_UNAVAILABLE",
    "EMBEDDING_BLOCKED_BY_POLICY",
    "PARSER_PARTIAL",
    "LOW_EVIDENCE_QUALITY",
]


class RetrieveContextRequest(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    target_asset_id: UUID
    target_asset_version: int = Field(ge=1)
    query: str | None = Field(default=None, max_length=512)
    top_k: int | None = Field(default=None, ge=1, le=20)
    retrieval_policy_version: str = Field(
        default="retrieval-policy-f004-v1",
        min_length=1,
        max_length=128,
    )


class ExpandedTerm(StrictLayer1V4Contract):
    term: str = Field(min_length=1, max_length=256)
    origin: TermOrigin


class PdfLocation(StrictLayer1V4Contract):
    location_kind: Literal["PDF_PAGE"] = "PDF_PAGE"
    page_start: int = Field(ge=1)
    page_end: int | None = Field(default=None, ge=1)


class HeadingBlockLocation(StrictLayer1V4Contract):
    location_kind: Literal["HEADING_BLOCK"] = "HEADING_BLOCK"
    heading_path: tuple[str, ...]
    block_ordinal: int = Field(ge=0)
    table_id: str | None = None
    row_start: int | None = Field(default=None, ge=0)
    row_end: int | None = Field(default=None, ge=0)


class TextRangeLocation(StrictLayer1V4Contract):
    location_kind: Literal["TEXT_RANGE"] = "TEXT_RANGE"
    line_start: int = Field(ge=1)
    line_end: int | None = Field(default=None, ge=1)


class StructuredPathLocation(StrictLayer1V4Contract):
    location_kind: Literal["STRUCTURED_PATH"] = "STRUCTURED_PATH"
    structured_path: str = Field(min_length=1, max_length=2048)


EvidenceLocation = Annotated[
    PdfLocation | HeadingBlockLocation | TextRangeLocation | StructuredPathLocation,
    Field(discriminator="location_kind"),
]


class EvidenceReference(StrictLayer1V4Contract):
    evidence_id: UUID
    chunk_id: UUID
    document_asset_id: UUID
    document_version_id: UUID
    source_asset_id: UUID
    source_asset_version: int = Field(ge=1)
    document_title: str
    document_role: DocumentRole
    location: EvidenceLocation
    content_checksum: str = Field(pattern=_SHA256_PATTERN)
    excerpt: str = Field(min_length=1, max_length=2000)
    retrieval_score: float = Field(ge=0, le=1)
    retrieval_method: RetrievalMethodName
    evidence_quality: EvidenceQualityName
    index_snapshot_id: UUID
    retrieval_id: UUID


class RetrievalScores(StrictLayer1V4Contract):
    fused: float | None = None
    lexical: float | None = None
    semantic: float | None = None


class ContextPackage(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    context_package_id: UUID
    retrieval_id: UUID
    tenant_id: str
    target_asset_id: UUID
    target_asset_version: int = Field(ge=1)
    query_fingerprint: str = Field(pattern=_SHA256_PATTERN)
    original_terms: tuple[str, ...] = Field(max_length=20)
    derived_terms: tuple[str, ...] = Field(max_length=20)
    expanded_terms: tuple[ExpandedTerm, ...] = Field(max_length=20)
    retrieval_policy_version: str
    retrieval_method: RetrievalMethodName
    result_status: ResultStatusName
    evidence: tuple[EvidenceReference, ...] = Field(max_length=20)
    scores: RetrievalScores | None = None
    access_filtered_count: int = Field(ge=0)
    warnings: tuple[RetrievalWarningName, ...]
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def created_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return value.astimezone(UTC)
