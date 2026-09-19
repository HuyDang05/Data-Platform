"""Document index, version, snapshot, and chunk identity rules."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID

_SHA256 = re.compile(r"^[a-f0-9]{64}$")
LocationPayload = dict[str, object]


class DocumentIndexState(StrEnum):
    REGISTERED = "REGISTERED"
    PARSING = "PARSING"
    INDEXING = "INDEXING"
    INDEXED = "INDEXED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


class ChunkLifecycleState(StrEnum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    TOMBSTONED = "TOMBSTONED"


class IndexSnapshotState(StrEnum):
    BUILDING = "BUILDING"
    PUBLISHED = "PUBLISHED"
    ABANDONED = "ABANDONED"


class DocumentRole(StrEnum):
    DATA_DICTIONARY = "DATA_DICTIONARY"
    ERD = "ERD"
    SRS = "SRS"
    SYSTEM_DESIGN = "SYSTEM_DESIGN"
    API_SPEC = "API_SPEC"
    SOP = "SOP"
    GLOSSARY = "GLOSSARY"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


def chunk_fingerprint(
    *,
    document_version_id: UUID,
    location: str,
    text_checksum: str,
    chunker_profile: str,
    overlap_policy: str,
) -> str:
    if _SHA256.fullmatch(text_checksum) is None:
        raise ValueError("text checksum must be SHA-256")
    canonical = json.dumps(
        [
            str(document_version_id),
            location,
            text_checksum,
            chunker_profile,
            overlap_policy,
        ],
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def retrieval_chunk_is_current(
    *,
    chunk_state: ChunkLifecycleState,
    snapshot_state: IndexSnapshotState,
    snapshot_is_current: bool,
) -> bool:
    return (
        chunk_state is ChunkLifecycleState.ACTIVE
        and snapshot_state is IndexSnapshotState.PUBLISHED
        and snapshot_is_current
    )


@dataclass(frozen=True, slots=True)
class DocumentVersion:
    id: UUID
    tenant_id: str
    document_asset_id: UUID
    source_id: UUID
    asset_version_number: int
    content_checksum: str
    mime_type: str
    indexing_policy_version: str
    parser_profile: str
    created_at: datetime

    def __post_init__(self) -> None:
        if _SHA256.fullmatch(self.content_checksum) is None:
            raise ValueError("content checksum must be SHA-256")
        if self.asset_version_number < 1:
            raise ValueError("asset version must be positive")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")


@dataclass(frozen=True, slots=True)
class IndexSnapshot:
    id: UUID
    tenant_id: str
    document_version_id: UUID
    state: IndexSnapshotState
    chunk_count: int
    warning_count: int
    lexical_profile: str
    semantic_profile: str
    published_at: datetime | None
    created_at: datetime

    def __post_init__(self) -> None:
        if self.chunk_count < 0 or self.warning_count < 0:
            raise ValueError("snapshot counters must not be negative")
        if self.state is IndexSnapshotState.PUBLISHED and self.published_at is None:
            raise ValueError("published snapshot requires published_at")
        if self.state is not IndexSnapshotState.PUBLISHED and self.published_at is not None:
            raise ValueError("unpublished snapshot must not set published_at")


@dataclass(frozen=True, slots=True)
class DocumentIndex:
    tenant_id: str
    source_id: UUID
    document_asset_id: UUID
    document_role: DocumentRole
    state: DocumentIndexState
    current_document_version_id: UUID | None
    current_index_snapshot_id: UUID | None
    last_index_run_id: UUID | None
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    id: UUID
    fingerprint: str
    tenant_id: str
    document_version_id: UUID
    source_asset_id: UUID
    source_asset_version: int
    snapshot_id: UUID
    position: int
    heading_path: tuple[str, ...]
    location: LocationPayload
    text: str
    content_checksum: str
    parser_profile: str
    chunker_profile: str
    state: ChunkLifecycleState
    exact_terms: tuple[str, ...]


def mark_indexed(index: DocumentIndex, snapshot: IndexSnapshot) -> DocumentIndex:
    if snapshot.state is not IndexSnapshotState.PUBLISHED:
        raise ValueError("INDEXED requires a published snapshot")
    return replace(
        index,
        state=DocumentIndexState.INDEXED,
        current_document_version_id=snapshot.document_version_id,
        current_index_snapshot_id=snapshot.id,
    )


def index_artifacts_reusable(
    existing: DocumentVersion | None,
    *,
    content_checksum: str,
    indexing_policy_version: str,
) -> bool:
    return (
        existing is not None
        and existing.content_checksum == content_checksum
        and existing.indexing_policy_version == indexing_policy_version
    )


def retain_published_search_target(index: DocumentIndex | None) -> bool:
    return (
        index is not None
        and index.current_index_snapshot_id is not None
        and index.current_document_version_id is not None
    )


def mark_chunks_superseded(chunks: Sequence[DocumentChunk]) -> tuple[DocumentChunk, ...]:
    return tuple(replace(chunk, state=ChunkLifecycleState.SUPERSEDED) for chunk in chunks)
