"""Deterministic source selection and immutable conflict records."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .subjects import SemanticValue, ValueState
from .temporal import TimeInterval


class ConflictState(StrEnum):
    OPEN = "OPEN"
    RESOLVED_BY_POLICY = "RESOLVED_BY_POLICY"
    RESOLVED_BY_REVIEW = "RESOLVED_BY_REVIEW"
    DEFERRED = "DEFERRED"


@dataclass(frozen=True, slots=True)
class FieldCandidate:
    candidate_id: str
    semantic_key: str
    value: SemanticValue
    source_rank: int
    effective: TimeInterval
    verified: bool
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConflictRecord:
    conflict_id: str
    semantic_key: str
    candidate_ids: tuple[str, ...]
    state: ConflictState = ConflictState.OPEN
    resolution_id: str | None = None

    def __post_init__(self) -> None:
        if len(self.candidate_ids) < 2:
            raise ValueError("conflict requires at least two candidates")
        if self.state == ConflictState.OPEN and self.resolution_id is not None:
            raise ValueError("open conflict cannot carry a resolution")
        if (
            self.state
            in {
                ConflictState.RESOLVED_BY_POLICY,
                ConflictState.RESOLVED_BY_REVIEW,
            }
            and self.resolution_id is None
        ):
            raise ValueError("resolved conflict requires a resolution")


def choose_candidate(
    candidates: tuple[FieldCandidate, ...], event_time: object
) -> FieldCandidate | ConflictRecord | None:
    from datetime import datetime

    if not isinstance(event_time, datetime):
        raise TypeError("event_time must be datetime")
    valid = [
        item
        for item in candidates
        if item.value.state == ValueState.VALID and item.effective.contains(event_time)
    ]
    if not valid:
        return None
    best_key = max((int(item.verified), item.source_rank) for item in valid)
    winners = [item for item in valid if (int(item.verified), item.source_rank) == best_key]
    value_checksums = {item.value.value_checksum for item in winners}
    if len(value_checksums) == 1:
        return sorted(winners, key=lambda item: item.candidate_id)[0]
    return ConflictRecord(
        conflict_id="conflict:" + ":".join(sorted(item.candidate_id for item in winners)),
        semantic_key=winners[0].semantic_key,
        candidate_ids=tuple(sorted(item.candidate_id for item in winners)),
    )


def resolve_conflict(
    conflict: ConflictRecord, resolution_id: str, *, by_review: bool
) -> ConflictRecord:
    if conflict.state != ConflictState.OPEN:
        raise ValueError("only open conflicts may be resolved")
    return replace(
        conflict,
        state=(ConflictState.RESOLVED_BY_REVIEW if by_review else ConflictState.RESOLVED_BY_POLICY),
        resolution_id=resolution_id,
    )


__all__ = [
    "ConflictRecord",
    "ConflictState",
    "FieldCandidate",
    "choose_candidate",
    "resolve_conflict",
]
