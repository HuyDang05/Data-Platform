"""Canonical vector shard creation and encrypted staging."""

from __future__ import annotations

from hashlib import sha256

from ...domain.vectors import CanonicalVector, encode_shard
from ...ports.artifacts import ArtifactPort, ArtifactReceipt


def stage_vector_shard(
    *, organization_id: str, rows: tuple[tuple[str, CanonicalVector], ...], artifacts: ArtifactPort
) -> tuple[ArtifactReceipt, tuple[tuple[str, int, str], ...]]:
    payload, sidecar = encode_shard(rows)
    checksum = sha256(payload).hexdigest()
    receipt = artifacts.stage(
        organization_id=organization_id,
        purpose="M07_VECTOR_SHARD",
        payload=payload,
        plaintext_checksum=checksum,
    )
    if receipt.plaintext_checksum != checksum or not artifacts.verify(receipt):
        raise ValueError("vector staging receipt verification failed")
    return receipt, sidecar


__all__ = ["stage_vector_shard"]
