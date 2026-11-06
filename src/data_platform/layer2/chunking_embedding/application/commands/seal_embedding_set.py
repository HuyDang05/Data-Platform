"""Terminal-count and receipt gates for READY/COMMITTED sets."""

from __future__ import annotations

from ...domain.sessions import ChunkSet


def seal_embedding_set(
    chunk_set: ChunkSet,
    *,
    all_chunks_terminal: bool,
    citations_valid: bool,
    required_embeddings_complete: bool,
    staging_receipts_valid: bool,
    commit: bool,
    real_execution: bool = True,
) -> ChunkSet:
    ready = chunk_set.ready(
        all_chunks_terminal=all_chunks_terminal, citations_valid=citations_valid
    )
    if not commit:
        return ready
    return ready.commit(
        required_embeddings_complete=required_embeddings_complete,
        staging_receipts_valid=staging_receipts_valid,
        real_execution=real_execution,
    )


__all__ = ["seal_embedding_set"]
