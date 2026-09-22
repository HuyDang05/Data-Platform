"""ReviewTask status transitions. REASSIGNED is an assignment event, not a task status."""

from __future__ import annotations

from enum import StrEnum


class ReviewTaskStatus(StrEnum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    MORE_CONTEXT = "MORE_CONTEXT"
    APPROVED = "APPROVED"
    APPROVED_WITH_EDITS = "APPROVED_WITH_EDITS"
    REJECTED = "REJECTED"
    STALE = "STALE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class AssignmentStatus(StrEnum):
    UNASSIGNED = "UNASSIGNED"
    ASSIGNED = "ASSIGNED"
    CLAIMED = "CLAIMED"
    RELEASED = "RELEASED"
    REASSIGNED = "REASSIGNED"


class QuorumStatus(StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    SATISFIED = "SATISFIED"
    CONFLICTED = "CONFLICTED"


class SlaStatus(StrEnum):
    ON_TIME = "ON_TIME"
    DUE_SOON = "DUE_SOON"
    OVERDUE = "OVERDUE"


TERMINAL_STATUSES = frozenset(
    {
        ReviewTaskStatus.APPROVED,
        ReviewTaskStatus.APPROVED_WITH_EDITS,
        ReviewTaskStatus.REJECTED,
        ReviewTaskStatus.STALE,
        ReviewTaskStatus.EXPIRED,
        ReviewTaskStatus.CANCELLED,
    }
)

DECIDABLE_STATUSES = frozenset({ReviewTaskStatus.CLAIMED})

_TRANSITIONS: dict[ReviewTaskStatus, frozenset[ReviewTaskStatus]] = {
    ReviewTaskStatus.PENDING: frozenset(
        {ReviewTaskStatus.CLAIMED, ReviewTaskStatus.STALE, ReviewTaskStatus.CANCELLED}
    ),
    ReviewTaskStatus.CLAIMED: frozenset(
        {
            ReviewTaskStatus.PENDING,
            ReviewTaskStatus.APPROVED,
            ReviewTaskStatus.APPROVED_WITH_EDITS,
            ReviewTaskStatus.REJECTED,
            ReviewTaskStatus.MORE_CONTEXT,
            ReviewTaskStatus.STALE,
            ReviewTaskStatus.CANCELLED,
        }
    ),
    ReviewTaskStatus.MORE_CONTEXT: frozenset(
        {ReviewTaskStatus.STALE, ReviewTaskStatus.CANCELLED}
    ),
}


def is_terminal(status: ReviewTaskStatus) -> bool:
    return status in TERMINAL_STATUSES


def is_decidable(status: ReviewTaskStatus) -> bool:
    return status in DECIDABLE_STATUSES


def can_transition(current: ReviewTaskStatus, target: ReviewTaskStatus) -> bool:
    return target in _TRANSITIONS.get(current, frozenset())


def apply_transition(current: ReviewTaskStatus, target: ReviewTaskStatus) -> ReviewTaskStatus:
    if not can_transition(current, target):
        raise ValueError(f"illegal review transition {current} -> {target}")
    return target


def assert_claim_before_decide(status: ReviewTaskStatus) -> None:
    if status is not ReviewTaskStatus.CLAIMED:
        raise ValueError("review decision requires CLAIMED status")


def assert_expected_version(actual: int, expected: int) -> None:
    if actual != expected:
        raise ValueError("REVIEW_VERSION_CONFLICT: Review task version does not match")


def bump_version(version: int) -> int:
    if version < 1:
        raise ValueError("task version must be >= 1")
    return version + 1


def forbid_auto_approve() -> None:
    raise ValueError("overdue review must not auto-approve")
