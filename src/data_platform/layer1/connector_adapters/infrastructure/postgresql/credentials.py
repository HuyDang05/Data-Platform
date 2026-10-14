"""File-backed PostgreSQL credential resolution by opaque reference ID."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True, repr=False)
class UsernamePasswordCredential:
    username: str
    password: str

    def __post_init__(self) -> None:
        if not self.username.strip() or not self.password:
            raise ValueError("PostgreSQL credential material is incomplete")

    def __repr__(self) -> str:
        return "UsernamePasswordCredential(username=<redacted>, password=<redacted>)"


class CredentialResolver(Protocol):
    def resolve(self, credential_ref_id: UUID) -> UsernamePasswordCredential: ...


class FileCredentialResolver:
    """Resolve one configured reference without putting its secret in settings or source config."""

    def __init__(self, *, reference_id: UUID, username: str, password_file: Path) -> None:
        self._reference_id = reference_id
        self._username = username
        self._password_file = password_file

    def resolve(self, credential_ref_id: UUID) -> UsernamePasswordCredential:
        if credential_ref_id != self._reference_id:
            raise LookupError("credential reference is not configured")
        if not self._password_file.is_file():
            raise LookupError("credential reference material is unavailable")
        password = self._password_file.read_text(encoding="utf-8").strip()
        if not password:
            raise LookupError("credential reference material is unavailable")
        return UsernamePasswordCredential(self._username, password)
