"""Persistence boundary for document versions, snapshots, and chunks."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.document_index import (
    DocumentChunk,
    DocumentIndex,
    DocumentVersion,
    IndexSnapshot,
)
from data_platform.layer1.domain.metadata import DataAsset


class DocumentIndexStore(Protocol):
    def load_document_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None: ...

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> DocumentIndex | None: ...

    def persist_document_index_artifacts(
        self,
        *,
        index: DocumentIndex,
        version: DocumentVersion,
        snapshot: IndexSnapshot,
        chunks: Sequence[DocumentChunk],
        previous_snapshot_id: UUID | None = None,
    ) -> None: ...
