"""Bounded deterministic M07 metrics."""

from __future__ import annotations

from dataclasses import dataclass

from .citations import union_interval_length


def ratio_bp(numerator: int, denominator: int, *, empty_value: int = 0) -> int:
    if numerator < 0 or denominator < 0:
        raise ValueError("metric counts cannot be negative")
    if denominator == 0:
        return empty_value
    return min(10000, round(numerator * 10000 / denominator))


def source_coverage_bp(intervals: tuple[tuple[int, int], ...], source_length: int) -> int:
    return ratio_bp(union_interval_length(intervals), source_length, empty_value=10000)


@dataclass(frozen=True, slots=True)
class ChunkMetrics:
    source_coverage_bp: int
    overlap_ratio_bp: int
    duplicate_ratio_bp: int
    embedding_eligibility_bp: int
    cache_hit_bp: int
    failure_bp: int

    @classmethod
    def calculate(
        cls,
        *,
        covered_source_cp: int,
        total_source_cp: int,
        overlap_tokens: int,
        total_tokens: int,
        duplicate_chunks: int,
        total_chunks: int,
        eligible: int,
        cache_hits: int,
        failures: int,
    ) -> ChunkMetrics:
        return cls(
            ratio_bp(covered_source_cp, total_source_cp, empty_value=10000),
            ratio_bp(overlap_tokens, total_tokens),
            ratio_bp(duplicate_chunks, total_chunks),
            ratio_bp(eligible, total_chunks),
            ratio_bp(cache_hits, eligible),
            ratio_bp(failures, eligible),
        )


__all__ = ["ChunkMetrics", "ratio_bp", "source_coverage_bp"]
