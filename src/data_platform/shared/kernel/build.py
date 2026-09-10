"""Immutable application build provenance."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime

_SEMVER_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
_GIT_SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
_MIGRATION_HEAD_PATTERN = re.compile(r"^[a-z0-9_]{1,64}$")


@dataclass(frozen=True, slots=True)
class ApplicationBuild:
    """One validated build identity shared by API and worker."""

    application_name: str
    application_version: str
    source_revision: str
    built_at: datetime
    supported_migration_heads: frozenset[str]

    def __post_init__(self) -> None:
        if self.application_name != "data-platform":
            raise ValueError("application_name must be data-platform")
        if not _SEMVER_PATTERN.fullmatch(self.application_version):
            raise ValueError("application_version must be valid SemVer")
        if not _GIT_SHA_PATTERN.fullmatch(self.source_revision):
            raise ValueError("source_revision must be a 40-character lowercase git SHA")
        if self.built_at.tzinfo is None or self.built_at.utcoffset() is None:
            raise ValueError("built_at must be timezone-aware UTC")
        if self.built_at.utcoffset() != UTC.utcoffset(self.built_at):
            raise ValueError("built_at must be timezone-aware UTC")
        if not self.supported_migration_heads:
            raise ValueError("supported_migration_heads must not be empty")
        if any(
            not _MIGRATION_HEAD_PATTERN.fullmatch(head) for head in self.supported_migration_heads
        ):
            raise ValueError("supported migration head is invalid")
        object.__setattr__(self, "built_at", self.built_at.astimezone(UTC))

    def supports_migration_heads(self, current_heads: Collection[str]) -> bool:
        return frozenset(current_heads) == self.supported_migration_heads
