"""M03-owned discovery page contract produced by M02."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, CanonicalAttributesV1, StrictContract


class CoverageDeltaV1(StrictContract):
    completed_scopes: tuple[str, ...] = ()
    unresolved_scopes: tuple[str, ...] = ()
    warning_codes: tuple[str, ...] = ()


class BoundCursorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    cursor_kind: str = Field(min_length=1, max_length=64)
    opaque_value: str = Field(min_length=1, max_length=4096)
    binding_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")


class TechnicalItemV1(StrictContract):
    kind: Literal[
        "RELATION",
        "COLUMN",
        "CONSTRAINT",
        "INDEX",
        "COLLECTION",
        "VIEW",
        "OBJECT",
        "FILE",
        "API_OPERATION",
        "API_SCHEMA",
        "MCP_RESOURCE",
        "MCP_TEMPLATE",
        "MCP_TOOL",
        "MCP_PROMPT",
    ]
    identity: str = Field(min_length=1, max_length=2048)
    parent_identity: str | None = Field(default=None, max_length=2048)
    ordinal: int | None = Field(default=None, ge=0)
    attributes: CanonicalAttributesV1


class TechnicalDiscoveryPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    adapter_pin: AdapterPinV1
    source_id: UUID
    config_version_id: UUID
    discovery_run_id: UUID
    page_id: str = Field(min_length=1, max_length=256)
    page_sequence: int = Field(ge=1)
    page_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    page_byte_size: int = Field(ge=1, le=1_048_576)
    items: tuple[TechnicalItemV1, ...] = Field(min_length=1, max_length=1000)
    ordering: Literal["CANONICAL_IDENTITY", "PROVIDER_STABLE_TOKEN"]
    coverage_delta: CoverageDeltaV1
    next_cursor: BoundCursorV1 | None
    is_last_page: bool

    @model_validator(mode="after")
    def last_page_has_no_cursor(self) -> TechnicalDiscoveryPageV1:
        if self.is_last_page and self.next_cursor is not None:
            raise ValueError("last page cannot expose a next cursor")
        return self
