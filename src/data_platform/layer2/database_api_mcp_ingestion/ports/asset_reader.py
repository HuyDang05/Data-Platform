"""Port to the Layer 1 v2 structured asset reader."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from data_platform.layer2.database_api_mcp_ingestion.domain import (
    BsonValue,
    IngestionPolicy,
    SourceBinding,
)


@dataclass(frozen=True, slots=True)
class StructuredPageRecord:
    ordinal: int
    document: BsonValue
    raw_bson_size: int
    provider_checksum: str


@dataclass(frozen=True, slots=True)
class StructuredPage:
    batch_id: str
    records: tuple[StructuredPageRecord, ...]
    raw_bson_bytes: int
    next_cursor: str | None
    checkpoint: str
    source_observed_at: datetime
    observation_mode: str
    observation_boundary: str
    provider_checksum: str
    complete: bool


class PublishedStructuredAssetReader(Protocol):
    def read_page(
        self,
        binding: SourceBinding,
        policy: IngestionPolicy,
        *,
        cursor: str | None,
    ) -> StructuredPage: ...


__all__ = ["PublishedStructuredAssetReader", "StructuredPage", "StructuredPageRecord"]
