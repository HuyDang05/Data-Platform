"""M02-owned immutable raw content port; it is not Layer 3."""

from dataclasses import dataclass
from datetime import datetime
from typing import BinaryIO, Protocol


@dataclass(frozen=True, slots=True)
class StagedContent:
    content_key: str
    checksum: str
    size: int
    staged_at: datetime


class RawContentStore(Protocol):
    def stage(self, organization_id: str, content_key: str, content: bytes) -> StagedContent: ...
    def open(self, organization_id: str, content_key: str) -> BinaryIO: ...
    def delete_orphan(self, organization_id: str, content_key: str) -> bool: ...


__all__ = ["RawContentStore", "StagedContent"]
