"""Canonical hashing for M08 semantic identities."""

import json
from hashlib import sha256


def canonical_hash(namespace: str, value: object) -> str:
    material = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(f"{namespace}\0{material}".encode()).hexdigest()


def publication_key(org: str, scope_key: str, version: int, checksum: str) -> str:
    return canonical_hash("L2-M08-PUBLICATION-KEY-V1", [org, scope_key, version, checksum])


__all__ = ["canonical_hash", "publication_key"]
