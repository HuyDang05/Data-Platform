"""Deterministic bounded multi-pass candidate admission."""

from dataclasses import dataclass

from .canonicalization import canonical_pair, digest
from .errors import EntityResolutionError, ErrorCode


@dataclass(frozen=True, slots=True)
class BlockHit:
    left: str
    right: str
    block_code: str
    priority: int
    evidence_root: str


@dataclass(frozen=True, slots=True)
class CandidateSeed:
    candidate_id: str
    left: str
    right: str
    admissions: tuple[BlockHit, ...]
    rank: int


def generate_candidates(hits: list[BlockHit], *, max_candidates: int) -> tuple[CandidateSeed, ...]:
    grouped: dict[tuple[str, str], list[BlockHit]] = {}
    for hit in hits:
        pair = canonical_pair(hit.left, hit.right)
        grouped.setdefault(pair, []).append(hit)
    ranked = sorted(
        grouped.items(),
        key=lambda item: (-max(hit.priority for hit in item[1]), item[0]),
    )
    if len(ranked) > max_candidates:
        ranked = ranked[:max_candidates]
    if max_candidates < 1:
        raise EntityResolutionError(ErrorCode.BOUNDED_WORK_EXCEEDED)
    return tuple(
        CandidateSeed(
            candidate_id=digest("candidate", pair),
            left=pair[0],
            right=pair[1],
            admissions=tuple(
                sorted(items, key=lambda hit: (-hit.priority, hit.block_code, hit.evidence_root))
            ),
            rank=rank,
        )
        for rank, (pair, items) in enumerate(ranked)
    )


__all__ = ["BlockHit", "CandidateSeed", "generate_candidates"]
