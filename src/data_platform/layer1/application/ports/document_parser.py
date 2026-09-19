"""Parser adapters turn trusted bytes into untrusted document text blocks."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.domain.document_index import LocationPayload


@dataclass(frozen=True, slots=True)
class ParsedBlock:
    ordinal: int
    kind: str
    heading_path: tuple[str, ...]
    location: LocationPayload
    text: str
    text_checksum: str


class DocumentParser(Protocol):
    profile_id: str
    media_types: frozenset[str]

    def parse(self, content: DocumentContent) -> Sequence[ParsedBlock]: ...
