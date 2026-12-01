"""M07 V2 masked chunk, citation and document-metadata page contracts."""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Literal

from pydantic import Field, JsonValue, model_validator

from .common import (
    Classification,
    OrganizationId,
    Sha256,
    StrictContractV2,
    Text,
    canonical_json_bytes,
)

#: Published ordering of the M07 chunk-set collection root (see ``chunk_set_root``).
CHUNK_SET_ROOT_PROFILE = "L2-M07-CHUNK-SET-ROOT-1"


def m07_domain_hash(domain: str, value: object) -> str:
    """Public twin of the M07 domain hash for string/integer payloads (contract-tested)."""
    digest = sha256()
    digest.update(b"data-platform:l2:m07\x00")
    digest.update(domain.encode("ascii"))
    digest.update(b"\x00")
    digest.update(canonical_json_bytes(value))
    return digest.hexdigest()


def m07_collection_root(domain: str, ordered_checksums: list[str]) -> str:
    return m07_domain_hash(f"collection:{domain}:v1", list(ordered_checksums))


def chunk_set_root(ordered_content_checksums: list[str], ordered_exclusion_ids: list[str]) -> str:
    """``L2-M07-CHUNK-SET-ROOT-1``: chunk content checksums in chunk order, then
    ``excluded:<chunk_set_id>:<element_id>`` in source line order."""
    return m07_collection_root(
        "chunk-set",
        [*ordered_content_checksums, *(f"excluded:{item}" for item in ordered_exclusion_ids)],
    )


class ChunkMaterializationItemV2(StrictContractV2):
    """One immutable chunk; the post-mask text is opened by ``masked_text_ref`` only."""

    chunk_id: Text
    chunk_version: int = Field(ge=1)
    chunk_checksum: Sha256
    ordinal: int = Field(ge=0)
    masked_text_ref: Text
    text_checksum: Sha256
    citation_map_id: Text
    citation_checksum: Sha256
    citation_map: dict[str, JsonValue] = Field(default_factory=dict)
    asset_id: Text | None = None
    document_id: Text | None = None
    document_type: Text | None = None
    classification: Classification

    @model_validator(mode="after")
    def citation_binding(self) -> ChunkMaterializationItemV2:
        citation: dict[str, Any] = dict(self.citation_map)
        if citation:
            if citation.get("citation_map_id") != self.citation_map_id:
                raise ValueError("citation map identity differs from the chunk binding")
            if citation.get("checksum") != self.citation_checksum:
                raise ValueError("citation map checksum differs from the chunk binding")
            if citation.get("rendered_text_checksum") != self.text_checksum:
                raise ValueError("citation map is bound to another rendered text")
        return self


class ChunkMaterializationPageV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.chunk-materialization-page.v2"] = (
        "data-platform.l2.m07.chunk-materialization-page.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["CHUNK_PAGE"] = "CHUNK_PAGE"
    organization_id: OrganizationId
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    collection_root: Sha256
    page_checksum: Sha256
    items: tuple[ChunkMaterializationItemV2, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)


__all__ = [
    "CHUNK_SET_ROOT_PROFILE",
    "ChunkMaterializationItemV2",
    "ChunkMaterializationPageV2",
    "chunk_set_root",
    "m07_collection_root",
    "m07_domain_hash",
]
