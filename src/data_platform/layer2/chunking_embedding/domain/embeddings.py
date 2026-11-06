"""Embedding request/response integrity and partial retry semantics."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .errors import M07DomainError, M07ErrorCode


class ItemResultState(StrEnum):
    VECTOR = "VECTOR"
    TRANSIENT_FAILURE = "TRANSIENT_FAILURE"
    PERMANENT_FAILURE = "PERMANENT_FAILURE"


@dataclass(frozen=True, slots=True)
class EmbeddingRequestItem:
    item_id: str
    input_hash: str
    token_count: int
    byte_count: int


@dataclass(frozen=True, slots=True)
class EmbeddingResponseItem:
    item_id: str
    state: ItemResultState
    vector: tuple[float, ...] | None = None
    error_code: str | None = None

    def __post_init__(self) -> None:
        if self.state == ItemResultState.VECTOR and self.vector is None:
            raise ValueError("successful item requires vector")
        if self.state != ItemResultState.VECTOR and not self.error_code:
            raise ValueError("failed item requires error code")


@dataclass(frozen=True, slots=True)
class Reconciliation:
    successful: tuple[EmbeddingResponseItem, ...]
    retry_item_ids: tuple[str, ...]
    terminal: tuple[EmbeddingResponseItem, ...]


def form_batch(
    items: tuple[EmbeddingRequestItem, ...], *, max_items: int, max_tokens: int, max_bytes: int
) -> tuple[EmbeddingRequestItem, ...]:
    selected: list[EmbeddingRequestItem] = []
    tokens = bytes_count = 0
    for item in items:
        if selected and (
            len(selected) >= min(32, max_items)
            or tokens + item.token_count > max_tokens
            or bytes_count + item.byte_count > max_bytes
        ):
            break
        if item.token_count > max_tokens or item.byte_count > max_bytes:
            continue
        selected.append(item)
        tokens += item.token_count
        bytes_count += item.byte_count
    return tuple(selected)


def reconcile_response(
    expected: tuple[EmbeddingRequestItem, ...],
    response_items: tuple[EmbeddingResponseItem, ...],
    *,
    expected_fingerprint: str,
    actual_fingerprint: str,
    dimension: int,
) -> Reconciliation:
    if expected_fingerprint != actual_fingerprint:
        raise M07DomainError(M07ErrorCode.PROFILE_FINGERPRINT_MISMATCH)
    expected_ids = {item.item_id for item in expected}
    seen: set[str] = set()
    successful: list[EmbeddingResponseItem] = []
    transient: list[str] = []
    terminal: list[EmbeddingResponseItem] = []
    for item in response_items:
        if item.item_id not in expected_ids or item.item_id in seen:
            raise M07DomainError(M07ErrorCode.RESPONSE_INTEGRITY_FAILURE)
        seen.add(item.item_id)
        if item.state == ItemResultState.VECTOR:
            if item.vector is None or len(item.vector) != dimension:
                raise M07DomainError(M07ErrorCode.DIMENSION_MISMATCH)
            successful.append(item)
        elif item.state == ItemResultState.TRANSIENT_FAILURE:
            transient.append(item.item_id)
        else:
            terminal.append(item)
    missing = [item.item_id for item in expected if item.item_id not in seen]
    retry_ids = set(missing + transient)
    retry_order = tuple(item.item_id for item in expected if item.item_id in retry_ids)
    return Reconciliation(tuple(successful), retry_order, tuple(terminal))


__all__ = [
    "EmbeddingRequestItem",
    "EmbeddingResponseItem",
    "ItemResultState",
    "Reconciliation",
    "form_batch",
    "reconcile_response",
]
