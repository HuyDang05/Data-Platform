"""Framework-free L4-M03 domain model."""

from .capabilities import (
    CapabilityDecision,
    CapabilityState,
    EnforcementPoint,
    FilterDimension,
    FilterProof,
)
from .errors import ReasonCode, RetrievalStatus, Retryability, StructuredRetrieverError
from .execution import ExecutionContext, ExecutionState, FailureBehavior, Necessity
from .hits import FieldState, FieldValue, NormalizedValue, StructuredHit
from .values import ExecutionBudget, FullSnapshotBinding, StructuredDirective, VersionRef

__all__ = [
    "CapabilityDecision",
    "CapabilityState",
    "EnforcementPoint",
    "ExecutionBudget",
    "ExecutionContext",
    "ExecutionState",
    "FailureBehavior",
    "FieldState",
    "FieldValue",
    "FilterDimension",
    "FilterProof",
    "FullSnapshotBinding",
    "Necessity",
    "NormalizedValue",
    "ReasonCode",
    "RetrievalStatus",
    "Retryability",
    "StructuredDirective",
    "StructuredHit",
    "StructuredRetrieverError",
    "VersionRef",
]
