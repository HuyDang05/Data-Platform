"""Immutable identities, bindings, directives, and budgets for structured retrieval."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

SHA256_LENGTH = 64


class SelectorMode(StrEnum):
    CURRENT = "CURRENT"
    PINNED_MANIFEST = "PINNED_MANIFEST"


class QueryKind(StrEnum):
    GET_ENTITY = "GET_ENTITY"
    LIST_RECORDS = "LIST_RECORDS"
    LIST_FACTS = "LIST_FACTS"
    LIST_DOCUMENT_ELEMENTS = "LIST_DOCUMENT_ELEMENTS"
    LIST_MEMBERS = "LIST_MEMBERS"
    LIST_RELATIONS = "LIST_RELATIONS"
    LIST_ENTITY_RECORDS = "LIST_ENTITY_RECORDS"


class Classification(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


def _nonempty(value: str, name: str) -> None:
    if not value or value.strip() != value:
        raise ValueError(f"{name} is invalid")


def _checksum(value: str, name: str) -> None:
    if len(value) != SHA256_LENGTH or any(ch not in "0123456789abcdef" for ch in value):
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: str | int
    checksum: str

    def __post_init__(self) -> None:
        _nonempty(self.id, "version id")
        if isinstance(self.version, int) and self.version < 1:
            raise ValueError("version must be positive")
        if isinstance(self.version, str):
            _nonempty(self.version, "version")
        _checksum(self.checksum, "version checksum")


@dataclass(frozen=True, slots=True)
class FullSnapshotBinding:
    binding_ref: str
    organization_id: str
    scope_key: str
    selector_mode: SelectorMode | str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    projection_version: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "selector_mode", SelectorMode(self.selector_mode))
        for name in ("binding_ref", "organization_id", "scope_key", "manifest_id", "receipt_id"):
            _nonempty(getattr(self, name), name)
        if self.manifest_version < 1 or self.projection_version < 1:
            raise ValueError("manifest and projection versions must be positive")
        _checksum(self.manifest_checksum, "manifest checksum")
        _checksum(self.receipt_checksum, "receipt checksum")


_REQUIRED_PARAMS: dict[QueryKind, frozenset[str]] = {
    QueryKind.GET_ENTITY: frozenset({"entity_id"}),
    QueryKind.LIST_RECORDS: frozenset({"collection"}),
    QueryKind.LIST_FACTS: frozenset(),
    QueryKind.LIST_DOCUMENT_ELEMENTS: frozenset({"document_id"}),
    QueryKind.LIST_MEMBERS: frozenset({"entity_id"}),
    QueryKind.LIST_RELATIONS: frozenset({"entity_id", "direction"}),
    QueryKind.LIST_ENTITY_RECORDS: frozenset({"entity_id"}),
}


@dataclass(frozen=True, slots=True)
class StructuredDirective:
    query_kind: QueryKind | str
    params: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        kind = QueryKind(self.query_kind)
        params = dict(self.params)
        missing = _REQUIRED_PARAMS[kind] - params.keys()
        if missing:
            raise ValueError(f"{kind.value} is missing required parameters")
        if kind is QueryKind.LIST_RECORDS and not any(
            params.get(name)
            for name in ("business_key", "source_record_reference", "source_asset_id")
        ):
            raise ValueError("LIST_RECORDS requires a narrowing key")
        if kind is QueryKind.LIST_FACTS and not any(
            params.get(name) for name in ("fact_key", "subject_id")
        ):
            raise ValueError("LIST_FACTS requires a narrowing key")
        if kind is QueryKind.LIST_RELATIONS and params["direction"] not in {
            "INBOUND",
            "OUTBOUND",
            "BOTH",
        }:
            raise ValueError("relation direction is invalid")
        if any(not isinstance(key, str) or not key for key in params):
            raise ValueError("directive parameter name is invalid")
        object.__setattr__(self, "query_kind", kind)
        object.__setattr__(self, "params", MappingProxyType(params))


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    deadline_ms: int
    page_size: int
    cursor: str | None = None

    def __post_init__(self) -> None:
        if self.deadline_ms < 1 or self.page_size < 1 or self.page_size > 100:
            raise ValueError("execution budget is outside the initial profile")
        if self.cursor is not None:
            raise ValueError("cursor is disabled in the initial profile")

    def effective_limit(self, *server_limits: int) -> int:
        limits = (self.page_size, *server_limits)
        if any(limit < 1 for limit in limits):
            raise ValueError("limits must be positive")
        return min(limits)


@dataclass(frozen=True, slots=True)
class ItemIdentity:
    item_id: str
    item_kind: str

    def __post_init__(self) -> None:
        _nonempty(self.item_id, "item id")
        _nonempty(self.item_kind, "item kind")


@dataclass(frozen=True, slots=True)
class ArtifactReference:
    artifact_id: str
    checksum: str

    def __post_init__(self) -> None:
        _nonempty(self.artifact_id, "artifact id")
        _checksum(self.checksum, "artifact checksum")


__all__ = [
    "ArtifactReference",
    "Classification",
    "ExecutionBudget",
    "FullSnapshotBinding",
    "ItemIdentity",
    "QueryKind",
    "SelectorMode",
    "StructuredDirective",
    "VersionRef",
]
