"""Canonical vector matrix and sidecar serialization."""

from __future__ import annotations

import json
from hashlib import sha256

from ..domain.vectors import CanonicalVector, encode_shard


def serialize_vector_shard(
    rows: tuple[tuple[str, CanonicalVector], ...],
) -> tuple[bytes, bytes, str, str]:
    matrix, bindings = encode_shard(rows)
    sidecar = json.dumps(
        [
            {"item_id": item_id, "row_index": row, "row_checksum": checksum}
            for item_id, row, checksum in bindings
        ],
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return matrix, sidecar, sha256(matrix).hexdigest(), sha256(sidecar).hexdigest()


__all__ = ["serialize_vector_shard"]
