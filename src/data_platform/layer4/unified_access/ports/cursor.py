"""Opaque context-bound cursor boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CursorClaims:
    organization_id: str
    principal_id: str
    purpose: str
    policy_checksum: str
    request_hash: str
    snapshot_root: str
    position: int
    issued_at: datetime
    expires_at: datetime
    key_id: str


@dataclass(frozen=True, slots=True)
class CursorContext:
    organization_id: str
    principal_id: str
    purpose: str
    policy_checksum: str
    request_hash: str
    snapshot_root: str


class CursorPort(Protocol):
    def issue(self, claims: CursorClaims) -> str: ...

    def verify(self, token: str, expected: CursorContext | None = None) -> CursorClaims: ...


__all__ = ["CursorClaims", "CursorContext", "CursorPort"]
