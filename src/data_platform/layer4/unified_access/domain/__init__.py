"""Framework-free L4-M01 domain exports."""

from .lifecycle import AttemptState, QueryAttempt
from .limits import DEFAULT_LIMITS, BoundaryLimits
from .outcomes import (
    BranchOutcome,
    BranchState,
    ComposedOutcome,
    EvidenceRef,
    Requirement,
    ResultProjection,
    aggregate_status,
)
from .requests import QueryIntent, TrustedQueryContext, VerifiedPrincipal
from .snapshots import SnapshotBinding, SnapshotSet

__all__ = [
    "DEFAULT_LIMITS",
    "AttemptState",
    "BoundaryLimits",
    "BranchOutcome",
    "BranchState",
    "ComposedOutcome",
    "EvidenceRef",
    "QueryAttempt",
    "QueryIntent",
    "Requirement",
    "ResultProjection",
    "SnapshotBinding",
    "SnapshotSet",
    "TrustedQueryContext",
    "VerifiedPrincipal",
    "aggregate_status",
]
