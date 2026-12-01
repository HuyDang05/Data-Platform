"""Encrypted artifact staging boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ArtifactReceipt:
    artifact_ref: str
    plaintext_checksum: str
    encrypted_checksum: str
    byte_count: int
    encryption_key_ref: str


class ArtifactPort(Protocol):
    def stage(
        self, *, organization_id: str, purpose: str, payload: bytes, plaintext_checksum: str
    ) -> ArtifactReceipt: ...
    def open(self, *, organization_id: str, artifact_ref: str) -> bytes: ...
    def verify(self, receipt: ArtifactReceipt) -> bool: ...


__all__ = ["ArtifactPort", "ArtifactReceipt"]
