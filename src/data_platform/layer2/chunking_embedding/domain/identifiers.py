"""Organization-scoped, validated M07 identifiers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar, Self

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True, slots=True)
class ScopedIdentifier:
    organization_id: str
    value: str
    kind: ClassVar[str] = "id"

    def __post_init__(self) -> None:
        if not _SAFE_ID.fullmatch(self.organization_id) or not _SAFE_ID.fullmatch(self.value):
            raise ValueError(f"invalid {self.kind}")

    @classmethod
    def parse(cls, value: str) -> Self:
        organization_id, separator, local = value.partition("/")
        if not separator:
            raise ValueError(f"{cls.kind} must be organization scoped")
        return cls(organization_id, local)

    def __str__(self) -> str:
        return f"{self.organization_id}/{self.value}"


class SessionId(ScopedIdentifier):
    kind = "session id"


class ChunkSetId(ScopedIdentifier):
    kind = "chunk set id"


class ChunkId(ScopedIdentifier):
    kind = "chunk id"


class EmbeddingJobId(ScopedIdentifier):
    kind = "embedding job id"


class CacheEntryId(ScopedIdentifier):
    kind = "cache entry id"


class VectorShardId(ScopedIdentifier):
    kind = "vector shard id"


class EffectId(ScopedIdentifier):
    kind = "effect id"


__all__ = [
    "CacheEntryId",
    "ChunkId",
    "ChunkSetId",
    "EffectId",
    "EmbeddingJobId",
    "ScopedIdentifier",
    "SessionId",
    "VectorShardId",
]
