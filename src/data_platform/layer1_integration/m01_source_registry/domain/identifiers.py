"""Validated source-registry identifiers and strong ETags."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.errors import validation_error

_SCOPED_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
_SOURCE_KEY = re.compile(r"^[a-z][a-z0-9-]{2,63}$")


@dataclass(frozen=True, slots=True)
class SourceId:
    value: UUID

    def __post_init__(self) -> None:
        if self.value.version != 7:
            raise validation_error("L1-INVALID-SOURCE-ID", "source_id must be UUIDv7", "source_id")


@dataclass(frozen=True, slots=True)
class OrganizationId:
    value: str

    def __post_init__(self) -> None:
        if _SCOPED_ID.fullmatch(self.value) is None:
            raise validation_error(
                "L1-INVALID-ORGANIZATION", "organization_id is invalid", "organization_id"
            )


@dataclass(frozen=True, slots=True)
class SourceKey:
    value: str

    @classmethod
    def parse(cls, value: str) -> SourceKey:
        normalized = value.strip().lower()
        if _SOURCE_KEY.fullmatch(normalized) is None:
            raise validation_error(
                "L1-INVALID-SOURCE-KEY",
                "source_key must match ^[a-z][a-z0-9-]{2,63}$",
                "source_key",
            )
        return cls(normalized)


@dataclass(frozen=True, slots=True)
class DisplayName:
    value: str

    @classmethod
    def parse(cls, value: str) -> DisplayName:
        normalized = value.strip()
        if not 3 <= len(normalized) <= 120:
            raise validation_error(
                "L1-INVALID-DISPLAY-NAME", "display_name must be 3-120 characters", "display_name"
            )
        return cls(normalized)


@dataclass(frozen=True, slots=True)
class OwnerId:
    value: str

    def __post_init__(self) -> None:
        if not 1 <= len(self.value) <= 128 or self.value != self.value.strip():
            raise validation_error("L1-INVALID-OWNER", "owner identifier is invalid", "owner_id")


def strong_etag(source_id: SourceId, row_version: int) -> str:
    if row_version < 1:
        raise ValueError("row_version must be positive")
    return f'"m01-{source_id.value.hex}-{row_version}"'
