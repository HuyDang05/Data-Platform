"""Document-bytes acquisition boundary for indexing. Queue messages never carry files."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer1.domain.metadata import DataAsset


@dataclass(frozen=True, slots=True)
class DocumentContent:
    canonical_reference: str
    checksum_sha256: str
    media_type: str
    payload: bytes


class DocumentContentLoader(Protocol):
    def load(
        self,
        asset: DataAsset,
        *,
        tenant_id: str,
        expected_checksum: str,
        expected_version: int,
    ) -> DocumentContent: ...
