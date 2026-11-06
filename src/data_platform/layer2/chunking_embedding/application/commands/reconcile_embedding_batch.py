"""Provider envelope/item reconciliation."""

from __future__ import annotations

from ...domain.embeddings import (
    EmbeddingRequestItem,
    EmbeddingResponseItem,
    Reconciliation,
    reconcile_response,
)


def reconcile_embedding_batch(
    expected: tuple[EmbeddingRequestItem, ...],
    response_items: tuple[EmbeddingResponseItem, ...],
    *,
    expected_fingerprint: str,
    actual_fingerprint: str,
    dimension: int,
) -> Reconciliation:
    return reconcile_response(
        expected,
        response_items,
        expected_fingerprint=expected_fingerprint,
        actual_fingerprint=actual_fingerprint,
        dimension=dimension,
    )


__all__ = ["reconcile_embedding_batch"]
