"""Same-partition overlap selection."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OverlapSelection:
    start_token: int
    token_count: int
    text_start_cp: int
    text_end_cp_exclusive: int


def select_overlap_suffix(
    token_offsets: tuple[tuple[int, int], ...],
    *,
    requested_tokens: int,
    partition_matches: bool = True,
) -> OverlapSelection | None:
    if not partition_matches or requested_tokens <= 0 or not token_offsets:
        return None
    count = min(requested_tokens, 64, len(token_offsets))
    start = len(token_offsets) - count
    return OverlapSelection(start, count, token_offsets[start][0], token_offsets[-1][1])


def fit_overlap(
    *, primary_tokens: int, context_tokens: int, requested_overlap: int, hard_max_tokens: int
) -> int:
    """Overlap is the first content dropped; primary content is never truncated."""
    room = hard_max_tokens - primary_tokens - context_tokens
    return max(0, min(requested_overlap, 64, room))


__all__ = ["OverlapSelection", "fit_overlap", "select_overlap_suffix"]
