"""Resolved source-to-vector lineage projection."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChunkLineage:
    source_ref: str
    normalization_ref: str
    extraction_or_raw_ref: str
    chunk_policy_ref: str
    tokenizer_ref: str
    embedding_profile_ref: str
    run_ref: str
    checkpoint_ref: str


def read_lineage(**refs: str) -> ChunkLineage:
    required = tuple(ChunkLineage.__dataclass_fields__)
    if set(refs) != set(required) or any(not refs[name] for name in required):
        raise ValueError("lineage requires every exact reference")
    return ChunkLineage(**refs)


__all__ = ["ChunkLineage", "read_lineage"]
