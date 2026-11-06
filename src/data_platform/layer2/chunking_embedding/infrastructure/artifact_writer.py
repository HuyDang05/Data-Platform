"""Encrypted artifact wrapper with receipt verification."""

from __future__ import annotations

from hashlib import sha256

from ..ports.artifacts import ArtifactPort, ArtifactReceipt


class VerifiedArtifactWriter:
    def __init__(self, delegate: ArtifactPort) -> None:
        self._delegate = delegate

    def stage(
        self, *, organization_id: str, purpose: str, payload: bytes, plaintext_checksum: str
    ) -> ArtifactReceipt:
        if sha256(payload).hexdigest() != plaintext_checksum:
            raise ValueError("artifact plaintext checksum mismatch")
        receipt = self._delegate.stage(
            organization_id=organization_id,
            purpose=purpose,
            payload=payload,
            plaintext_checksum=plaintext_checksum,
        )
        if not receipt.encryption_key_ref or not self._delegate.verify(receipt):
            raise ValueError("artifact encryption receipt is invalid")
        return receipt

    def open(self, *, organization_id: str, artifact_ref: str) -> bytes:
        return self._delegate.open(organization_id=organization_id, artifact_ref=artifact_ref)

    def verify(self, receipt: ArtifactReceipt) -> bool:
        return self._delegate.verify(receipt)


__all__ = ["VerifiedArtifactWriter"]
