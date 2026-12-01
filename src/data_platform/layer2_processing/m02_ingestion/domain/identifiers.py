"""Domain-separated deterministic M02 identities."""

import hashlib
import json
from collections.abc import Iterable, Mapping

from .bson_values import BsonValue
from .canonicalization import canonical_bytes


def _hash(domain: str, *parts: bytes | str) -> str:
    digest = hashlib.sha256()
    digest.update(domain.encode("ascii") + b"\0")
    for part in parts:
        encoded = part if isinstance(part, bytes) else part.encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    return digest.hexdigest()


def binding_digest(values: Mapping[str, object]) -> str:
    encoded = json.dumps(values, sort_keys=True, separators=(",", ":"), default=str)
    return _hash("L2-M02-BINDING-V1", encoded)


def cursor_digest(cursor: str | None) -> str:
    return _hash("L2-M02-CURSOR-V1", cursor or "START")


def record_id(binding: str, typed_id: BsonValue) -> str:
    return _hash("L2-M02-RECORD-ID-V1", binding, canonical_bytes(typed_id))


def record_checksum(binding: str, document: BsonValue, observation_identity: str) -> str:
    return _hash("L2-M02-RECORD-BODY-V1", binding, observation_identity, canonical_bytes(document))


def semantic_batch_key(
    semantic_effect_key: str,
    binding: str,
    policy: str,
    ordering: str,
    input_cursor: str,
) -> str:
    """Scope replay identity to one workflow effect/session lineage.

    A fresh process restart intentionally owns a new semantic effect. Reusing a
    non-terminal batch from an older effect leaves the new session without its
    checkpoint and makes the caller repeat the same historical page forever.
    """

    return _hash(
        "L2-M02-SEMANTIC-BATCH-V2",
        semantic_effect_key,
        binding,
        policy,
        ordering,
        input_cursor,
    )


def batch_id(semantic_key: str, records: Iterable[tuple[str, str]], next_cursor: str) -> str:
    parts = [semantic_key]
    for identity, checksum in records:
        parts.extend((identity, checksum))
    parts.append(next_cursor)
    return _hash("L2-M02-BATCH-ID-V1", *parts)


def content_key(content: bytes) -> str:
    return _hash("L2-M02-CONTENT-V1", content)


def status_id(command_id: str, state: str, checkpoint: str | None) -> str:
    return _hash("L2-M02-STATUS-V1", command_id, state, checkpoint or "NONE")


def checkpoint_checksum(binding: str, sequence: int, cursor: str | None, batch: str) -> str:
    return _hash("L2-M02-CHECKPOINT-V1", binding, str(sequence), cursor or "EOF", batch)


__all__ = [
    "batch_id",
    "binding_digest",
    "checkpoint_checksum",
    "content_key",
    "cursor_digest",
    "record_checksum",
    "record_id",
    "semantic_batch_key",
    "status_id",
]
