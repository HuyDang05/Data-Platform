"""Structure-aware chunking owned by Layer 1 domain rules."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID, uuid4

from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentChunk,
    LocationPayload,
    chunk_fingerprint,
)

CHUNKER_PROFILE = "chunker.structure-f004.v1"


@dataclass(frozen=True, slots=True)
class StructureBlock:
    ordinal: int
    kind: str
    heading_path: tuple[str, ...]
    location: LocationPayload
    text: str
    text_checksum: str


def estimate_tokens(text: str) -> int:
    parts = text.split()
    return max(1, len(parts)) if text.strip() else 0


class StructureAwareChunker:
    profile_id = CHUNKER_PROFILE

    def __init__(
        self,
        *,
        target_tokens: int = 600,
        overlap_tokens: int = 80,
        max_tokens: int = 800,
    ) -> None:
        if target_tokens < 1 or max_tokens < target_tokens or overlap_tokens < 0:
            raise ValueError("chunker token policy is invalid")
        self._target = target_tokens
        self._overlap = overlap_tokens
        self._max = max_tokens

    @staticmethod
    def location_key(location: LocationPayload) -> str:
        return json.dumps(location, sort_keys=True, separators=(",", ":"))

    def chunk(
        self,
        *,
        document_version_id: UUID,
        source_asset_id: UUID,
        source_asset_version: int,
        blocks: Sequence[StructureBlock],
        parser_profile: str,
        tenant_id: str = "local-demo",
        snapshot_id: UUID | None = None,
    ) -> tuple[DocumentChunk, ...]:
        resolved_snapshot = snapshot_id or uuid4()
        produced: list[DocumentChunk] = []
        position = 0
        for block in blocks:
            pieces = (
                self._split_table(block)
                if block.kind == "table"
                else self._split_text(block.text)
            )
            for piece in pieces:
                checksum = sha256(piece.encode()).hexdigest()
                location = dict(block.location)
                fingerprint = chunk_fingerprint(
                    document_version_id=document_version_id,
                    location=self.location_key(location),
                    text_checksum=checksum,
                    chunker_profile=CHUNKER_PROFILE,
                    overlap_policy=str(self._overlap),
                )
                produced.append(
                    DocumentChunk(
                        id=uuid4(),
                        fingerprint=fingerprint,
                        tenant_id=tenant_id,
                        document_version_id=document_version_id,
                        source_asset_id=source_asset_id,
                        source_asset_version=source_asset_version,
                        snapshot_id=resolved_snapshot,
                        position=position,
                        heading_path=block.heading_path,
                        location=location,
                        text=piece,
                        content_checksum=checksum,
                        parser_profile=parser_profile,
                        chunker_profile=CHUNKER_PROFILE,
                        state=ChunkLifecycleState.ACTIVE,
                        exact_terms=_exact_terms(piece),
                    )
                )
                position += 1
        return tuple(produced)

    def _split_table(self, block: StructureBlock) -> tuple[str, ...]:
        lines = [line for line in block.text.splitlines() if line.strip()]
        if not lines:
            return ()
        header = lines[0]
        body = lines[1:] or [""]
        groups: list[str] = []
        current: list[str] = [header]
        for line in body:
            candidate = "\n".join([*current, line])
            if estimate_tokens(candidate) > self._max and len(current) > 1:
                groups.append("\n".join(current))
                overflow = current[-self._overlap :] if self._overlap else []
                current = [header, *overflow, line] if overflow else [header, line]
            else:
                current.append(line)
        if current:
            groups.append("\n".join(current))
        return tuple(groups)

    def _split_text(self, text: str) -> tuple[str, ...]:
        tokens = text.split()
        if estimate_tokens(text) <= self._max:
            return (text,)
        groups: list[str] = []
        start = 0
        while start < len(tokens):
            end = min(len(tokens), start + self._target)
            groups.append(" ".join(tokens[start:end]))
            if end >= len(tokens):
                break
            start = max(end - self._overlap, start + 1)
        return tuple(groups)


def _exact_terms(text: str) -> tuple[str, ...]:
    found: list[str] = []
    for token in text.replace("`", " ").replace(",", " ").split():
        cleaned = token.strip("()[]{}<>\"'")
        if (
            cleaned
            and cleaned not in found
            and (any(marker in cleaned for marker in ("_", ".", "/")) or cleaned.isidentifier())
        ):
            found.append(cleaned)
    return tuple(found[:40])
