"""Versioned event-time semantic policy selection."""

from dataclasses import dataclass
from enum import StrEnum

from .errors import SemanticDomainError, SemanticErrorCode
from .temporal import TimeInterval


class PolicyLifecycle(StrEnum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    RETIRED = "RETIRED"


@dataclass(frozen=True, slots=True)
class SemanticPolicy:
    policy_id: str
    version: int
    checksum: str
    lifecycle: PolicyLifecycle
    effective: TimeInterval
    authority_rank: int
    retired_history_proven: bool = False

    def __post_init__(self) -> None:
        if not self.policy_id or self.version < 1 or len(self.checksum) != 64:
            raise ValueError("policy identity is invalid")
        if self.authority_rank < 0:
            raise ValueError("authority rank cannot be negative")


def select_policy(policies: tuple[SemanticPolicy, ...], event_time: object) -> SemanticPolicy:
    from datetime import datetime

    if not isinstance(event_time, datetime):
        raise TypeError("event_time must be datetime")
    eligible = [
        item
        for item in policies
        if item.effective.contains(event_time)
        and (
            item.lifecycle == PolicyLifecycle.APPROVED
            or (item.lifecycle == PolicyLifecycle.RETIRED and item.retired_history_proven)
        )
    ]
    if not eligible:
        raise SemanticDomainError(
            SemanticErrorCode.UNSUPPORTED_SEMANTIC_SCHEMA,
            "no approved event-time policy",
        )
    best_rank = max(item.authority_rank for item in eligible)
    winners = [item for item in eligible if item.authority_rank == best_rank]
    if len(winners) != 1:
        raise SemanticDomainError(SemanticErrorCode.CONFLICTING_POLICY)
    return winners[0]


__all__ = ["PolicyLifecycle", "SemanticPolicy", "select_policy"]
