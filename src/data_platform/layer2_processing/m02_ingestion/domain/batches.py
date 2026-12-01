"""Complete-page and immutable batch receipt invariants."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .errors import ConflictError, PartialBatchError, PayloadLimitError


@dataclass(frozen=True, slots=True)
class RecordIndex:
    ordinal: int
    record_id: str
    record_checksum: str
    typed_id_checksum: str
    content_offset: int
    content_length: int


@dataclass(frozen=True, slots=True)
class CompletePage:
    provider_batch_id: str
    raw_bson_bytes: int
    record_count: int
    next_cursor: str | None
    provider_checksum: str
    source_observed_at: datetime
    complete: bool = True

    def validate(self, *, max_records: int, max_raw_bytes: int) -> None:
        if not self.complete:
            raise PartialBatchError()
        if self.record_count > max_records or self.raw_bson_bytes > max_raw_bytes:
            raise PayloadLimitError()


@dataclass(frozen=True, slots=True)
class BatchReceipt:
    organization_id: str
    batch_reference_id: UUID
    session_id: UUID
    sequence: int
    semantic_batch_key: str
    batch_id: str
    input_cursor_digest: str
    next_cursor_digest: str
    content_key: str
    content_checksum: str
    format_version: str
    record_count: int
    raw_bson_bytes: int
    canonical_bytes: int
    source_observed_from: datetime
    source_observed_to: datetime
    ingested_at: datetime
    state: str = "STAGED"
    committed_at: datetime | None = None

    def commit(self, *, at: datetime) -> BatchReceipt:
        if self.state == "COMMITTED":
            return self
        if self.state != "STAGED":
            raise ConflictError("L2-M02-BATCH-NOT-STAGED")
        from dataclasses import replace

        return replace(self, state="COMMITTED", committed_at=at)

    @property
    def visible(self) -> bool:
        return self.state == "COMMITTED" and self.committed_at is not None


@dataclass(frozen=True, slots=True)
class CollectionRoot:
    """Complete-only immutable identity for every page committed by one session."""

    organization_id: str
    root_reference_id: UUID
    session_id: UUID
    root_checksum: str
    page_count: int
    total_record_count: int
    total_canonical_size_bytes: int
    first_page_sequence: int | None
    last_page_sequence: int | None
    source_observed_from: datetime | None
    source_observed_to: datetime | None
    terminal_checkpoint_reference_id: UUID
    format_version: str = "M02-RAW-COLLECTION-1"
    state: str = "SEALED"
    sealed_at: datetime | None = None

    @property
    def visible(self) -> bool:
        return self.state == "SEALED" and self.sealed_at is not None


__all__ = ["BatchReceipt", "CollectionRoot", "CompletePage", "RecordIndex"]
