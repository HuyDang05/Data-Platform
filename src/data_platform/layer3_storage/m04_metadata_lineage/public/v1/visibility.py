"""M04 → store visibility surface: read a store's current projection, apply activate/revoke.

Each store keeps its own monotonic CAS projection per (organization, scope). M04 drives it:
it reads the store's current projection, issues a deterministic, idempotent command bound to an
M04 COMPLETED receipt, and only then advances its own head (head ⇒ visible in every store).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

StoreModule = Literal["L3-M01", "L3-M02", "L3-M03"]


@dataclass(frozen=True, slots=True)
class StoreProjectionV1:
    """A store's current projection for one scope (``manifest_id`` None = never activated)."""

    manifest_id: str | None
    manifest_version: int | None
    projection_version: int


@dataclass(frozen=True, slots=True)
class StoreVisibilityRequestV1:
    action: Literal["ACTIVATE", "REVOKE"]
    command_id: str
    command_checksum: str
    organization_id: str
    correlation_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    expected_previous_manifest_version: int | None
    expected_projection_version: int
    issued_at: datetime


@dataclass(frozen=True, slots=True)
class StoreVisibilityOutcomeV1:
    status: Literal["APPLIED", "UNCHANGED", "FAILED"]
    projection_version: int
    retryable: bool = False
    safe_error_code: str | None = None


class StoreVisibilityV1(Protocol):
    @property
    def store_module(self) -> str: ...

    def current(self, organization_id: str, scope_key: str) -> StoreProjectionV1: ...

    def apply(self, request: StoreVisibilityRequestV1) -> StoreVisibilityOutcomeV1: ...


__all__ = [
    "StoreModule",
    "StoreProjectionV1",
    "StoreVisibilityOutcomeV1",
    "StoreVisibilityRequestV1",
    "StoreVisibilityV1",
]
