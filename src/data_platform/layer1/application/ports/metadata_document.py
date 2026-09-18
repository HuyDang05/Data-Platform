"""Approved metadata-document acquisition boundary for REST discovery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential


@dataclass(frozen=True, slots=True)
class MetadataDocument:
    content: bytes
    canonical_reference: str
    checksum_sha256: str
    media_type: str | None = None


class MetadataDocumentFetcher(Protocol):
    def fetch(
        self,
        reference: str,
        credential: ResolvedHttpCredential,
        *,
        max_bytes: int,
    ) -> MetadataDocument: ...
