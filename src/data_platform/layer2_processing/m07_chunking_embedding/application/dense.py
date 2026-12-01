"""Dense (profile B) chunk vectors with a tenant/profile/text scoped cache."""

from __future__ import annotations

import base64
import struct
from collections.abc import Callable, Sequence
from typing import Any

from ..domain.canonicalization import domain_hash
from ..domain.errors import M07DomainError, M07ErrorCode
from ..domain.vectors import canonicalize_vector
from ..ports.pipeline import DenseEncoderPort, StoreUnitOfWorkFactory

DENSE_BATCH = 16


def float32_payload(values: Sequence[float]) -> str:
    return base64.b64encode(struct.pack(f"<{len(values)}f", *values)).decode("ascii")


def float32_values(payload: str) -> tuple[float, ...]:
    raw = base64.b64decode(payload)
    return struct.unpack(f"<{len(raw) // 4}f", raw)


def dense_shard_identity(fingerprint: str, chunk_set_id: str) -> str:
    return f"dense:{fingerprint}:{chunk_set_id}"


def embed_chunk_rows(
    uow_factory: StoreUnitOfWorkFactory,
    encoder: DenseEncoderPort,
    organization_id: str,
    chunk_set_id: str,
    chunk_rows: Sequence[tuple[str, dict[str, Any]]],
    *,
    heartbeat: Callable[[], None] = lambda: None,
) -> tuple[str, dict[str, Any]] | None:
    """One shard row with an L2-normalized FLOAT32 vector per chunk (cache first)."""
    if not chunk_rows:
        return None
    keys = {
        identity: domain_hash(
            "embedding-cache:v1",
            {
                "organization_id": organization_id,
                "profile": encoder.fingerprint,
                "text": row["chunk"]["text_checksum"],
            },
        )
        for identity, row in chunk_rows
    }
    with uow_factory() as uow:
        cached = uow.store.get_many("cache", organization_id, tuple(keys.values()))
    vectors: dict[str, str] = {
        identity: str(cached[key]["vector"]) for identity, key in keys.items() if key in cached
    }
    missing = [identity for identity in keys if identity not in vectors]
    texts = {identity: str(row["text"]) for identity, row in chunk_rows}
    fresh: list[tuple[str, dict[str, Any]]] = []
    for start in range(0, len(missing), DENSE_BATCH):
        batch = missing[start : start + DENSE_BATCH]
        encoded = list(encoder.encode_documents([texts[item] for item in batch]))
        if len(encoded) != len(batch):
            raise M07DomainError(M07ErrorCode.RESPONSE_INTEGRITY_FAILURE)
        for identity, values in zip(batch, encoded, strict=True):
            vector = canonicalize_vector(tuple(float(value) for value in values), encoder.dimension)
            payload = float32_payload(vector.values)
            vectors[identity] = payload
            fresh.append(
                (
                    keys[identity],
                    {
                        "vector": payload,
                        "checksum": vector.checksum,
                        "profile": encoder.fingerprint,
                    },
                )
            )
        heartbeat()
    if fresh:
        with uow_factory() as uow:
            uow.store.upsert_many("cache", organization_id, fresh)
            uow.commit()
    return (
        dense_shard_identity(encoder.fingerprint, chunk_set_id),
        {
            "aggregate_id": chunk_set_id,
            "profile_fingerprint": encoder.fingerprint,
            "dimension": encoder.dimension,
            "vectors": dict(sorted(vectors.items())),
        },
    )


__all__ = [
    "DENSE_BATCH",
    "dense_shard_identity",
    "embed_chunk_rows",
    "float32_payload",
    "float32_values",
]
