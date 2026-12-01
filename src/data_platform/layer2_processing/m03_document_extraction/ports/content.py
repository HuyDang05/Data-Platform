"""Immutable M03-local raw, unit and root content ports."""

from dataclasses import dataclass
from datetime import datetime
from typing import BinaryIO, Literal, Protocol


@dataclass(frozen=True, slots=True)
class ContentReceipt:
    organization_id: str
    kind: Literal["RAW", "UNIT", "ROOT"]
    content_key: str
    checksum_sha256: str
    size_bytes: int
    sealed: bool
    recorded_at: datetime


class ExtractionContentStore(Protocol):
    def stage(self, organization_id: str, kind: str, content_key: str) -> ContentReceipt: ...
    def append(self, organization_id: str, content_key: str, content: bytes) -> ContentReceipt: ...
    def seal(self, organization_id: str, content_key: str) -> ContentReceipt: ...
    def open(self, organization_id: str, content_key: str) -> BinaryIO: ...
    def read_range(self, organization_id: str, content_key: str, start: int, end: int) -> bytes: ...
    def delete_orphan(self, organization_id: str, content_key: str) -> bool: ...


__all__ = ["ContentReceipt", "ExtractionContentStore"]
