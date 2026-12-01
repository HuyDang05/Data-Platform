"""Injected framework-free ports used by the M03 application service."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Protocol

from ..domain.hits import StructuredHit


class CuratedCallStatus(StrEnum):
    OK = "OK"
    NOT_FOUND = "NOT_FOUND"
    ACCESS_DENIED = "ACCESS_DENIED"
    FILTER_UNSUPPORTED = "FILTER_UNSUPPORTED"
    SNAPSHOT_MISMATCH = "SNAPSHOT_MISMATCH"
    CURSOR_INVALID = "CURSOR_INVALID"
    NOT_READY = "NOT_READY"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class PortAuthorization:
    principal_id: str
    roles: tuple[str, ...]
    data_scopes: tuple[str, ...]
    purpose_code: str
    policy_version: str
    obligation_codes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StoreAccessGrant:
    """Server-derived L3-M01 read access for one principal (never taken from the caller).

    ``roles`` are the curated-store read roles the reviewed role mapping grants the principal,
    ``pii`` whether CONFIDENTIAL/RESTRICTED values may be shown, and ``purpose_code`` the store
    purpose recorded by the curated store.
    """

    roles: tuple[str, ...]
    purpose_code: str
    pii: bool = False

    def __post_init__(self) -> None:
        if not self.roles or not self.purpose_code:
            raise ValueError("store access grant requires roles and a purpose")


@dataclass(frozen=True, slots=True)
class CuratedPortRequest:
    request_id: str
    correlation_id: str
    organization_id: str
    scope_key: str
    binding_ref: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    projection_version: int
    query_kind: str
    query_params: Mapping[str, Any]
    limit: int
    timeout_ms: int
    cursor: None = None
    authorization: PortAuthorization | None = None
    selector_mode: str = "CURRENT"
    historical_access_reason: str | None = None

    def __post_init__(self) -> None:
        if self.limit < 1 or self.limit > 100 or self.timeout_ms < 1 or self.cursor is not None:
            raise ValueError("port request exceeds the initial execution profile")
        if self.selector_mode not in {"CURRENT", "PINNED_MANIFEST"}:
            raise ValueError("unsupported snapshot selector")
        object.__setattr__(self, "query_params", MappingProxyType(dict(self.query_params)))


@dataclass(frozen=True, slots=True)
class CuratedPortItem:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    projection_version: int
    query_kind: str
    hit: StructuredHit


@dataclass(frozen=True, slots=True)
class CuratedCallOutcome:
    status: CuratedCallStatus
    request_id: str
    correlation_id: str
    organization_id: str
    scope_key: str
    items: tuple[CuratedPortItem, ...] = ()
    safe_error_code: str | None = None
    safe_error_message: str | None = None
    next_cursor: str | None = None


class CuratedReadPort(Protocol):
    def read(self, request: CuratedPortRequest) -> CuratedCallOutcome: ...


class Clock(Protocol):
    def now_ms(self) -> int: ...


class Cancellation(Protocol):
    def cancelled(self) -> bool: ...


__all__ = [
    "Cancellation",
    "Clock",
    "CuratedCallOutcome",
    "CuratedCallStatus",
    "CuratedPortItem",
    "CuratedPortRequest",
    "CuratedReadPort",
    "PortAuthorization",
    "StoreAccessGrant",
]
