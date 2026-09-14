"""Credential resolution boundary for PostgreSQL source operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ResolvedPostgresqlCredential:
    """Ephemeral credential whose values are excluded from repr output."""

    username: str = field(repr=False)
    password: str = field(repr=False)


class CredentialResolver(Protocol):
    def resolve(self, credential_ref: str) -> ResolvedPostgresqlCredential: ...
