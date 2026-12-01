"""Knowledge query V1 public request contract."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from .common import Identifier, OrganizationId, Purpose, Sha256, StrictContract, UtcContract


class StructuredQueryV1(StrictContract):
    kind: Literal["CUSTOMER", "ORDER", "TICKET", "ENTITY", "ARTIFACT"]
    identifier: Identifier


class QueryFilterV1(StrictContract):
    field: Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9_.]*$")]
    operator: Literal["EQ", "IN", "PREFIX"]
    value: str | tuple[str, ...]

    @model_validator(mode="after")
    def coherent_value(self) -> Self:
        if isinstance(self.value, str):
            if not self.value or len(self.value) > 512 or self.operator == "IN":
                raise ValueError("invalid scalar filter value")
        elif (
            self.operator != "IN"
            or not 1 <= len(self.value) <= 50
            or len(set(self.value)) != len(self.value)
            or any(len(item) > 512 for item in self.value)
        ):
            raise ValueError("invalid IN filter value")
        return self


class SnapshotPinV1(StrictContract):
    scope_key: Identifier
    manifest_id: Identifier
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256


class CurrentSnapshotSelectorV1(StrictContract):
    mode: Literal["CURRENT"] = "CURRENT"


class PinnedSnapshotSelectorV1(StrictContract):
    mode: Literal["PINNED"] = "PINNED"
    pins: tuple[SnapshotPinV1, ...] = Field(min_length=1, max_length=16)

    @field_validator("pins")
    @classmethod
    def unique_pin_scopes(cls, value: tuple[SnapshotPinV1, ...]) -> tuple[SnapshotPinV1, ...]:
        scopes = tuple(item.scope_key for item in value)
        if len(scopes) != len(set(scopes)):
            raise ValueError("snapshot pin scopes must be unique")
        return value


SnapshotSelectorV1 = Annotated[
    CurrentSnapshotSelectorV1 | PinnedSnapshotSelectorV1, Field(discriminator="mode")
]


class KnowledgeQueryV1(UtcContract):
    contract: Literal["data-platform.l4.m01.knowledge-query.v1"] = (
        "data-platform.l4.m01.knowledge-query.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: UUID
    correlation_id: UUID | None = None
    organization_id: OrganizationId
    purpose: Purpose
    query_mode: Literal["AUTO", "STRUCTURED", "LEXICAL", "DENSE", "HYBRID", "GRAPH", "LINEAGE"]
    text_query: str | None = None
    structured_query: StructuredQueryV1 | None = None
    scope_keys: tuple[Identifier, ...] = Field(min_length=1, max_length=16)
    filters: tuple[QueryFilterV1, ...] = Field(default=(), max_length=32)
    snapshot_selector: SnapshotSelectorV1
    top_k: int = Field(ge=1, le=20)
    page_size: int = Field(ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=4096)
    deadline: datetime

    @field_validator("deadline")
    @classmethod
    def deadline_is_utc(cls, value: datetime) -> datetime:
        return cls.require_utc(value)

    @field_validator("text_query")
    @classmethod
    def text_query_is_byte_bounded(cls, value: str | None) -> str | None:
        if value is not None and (not value or len(value.encode("utf-8")) > 8192):
            raise ValueError("text_query must contain 1..8192 UTF-8 bytes")
        return value

    @field_validator("scope_keys")
    @classmethod
    def scopes_are_unique(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) != len(set(value)):
            raise ValueError("scope_keys must be unique")
        return value

    @model_validator(mode="after")
    def coherent_query(self) -> Self:
        if (self.text_query is None) == (self.structured_query is None):
            raise ValueError("exactly one query payload is required")
        if self.query_mode == "STRUCTURED" and self.structured_query is None:
            raise ValueError("STRUCTURED requires structured_query")
        if self.query_mode in {"LEXICAL", "DENSE", "HYBRID"} and self.text_query is None:
            raise ValueError("text mode requires text_query")
        if isinstance(self.snapshot_selector, PinnedSnapshotSelectorV1) and {
            item.scope_key for item in self.snapshot_selector.pins
        } != set(self.scope_keys):
            raise ValueError("PINNED scopes must exactly match scope_keys")
        return self


__all__ = [name for name in globals() if name.endswith("V1")]
