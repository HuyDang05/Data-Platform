"""Public framework-free domain surface for L1-M03."""

from .canonicalization import canonical_json, canonical_structure, fingerprint
from .classification import StructuralDiff, classify
from .errors import M03DomainError
from .publication import PublicationDecision, PublicationGates, decide_publication
from .runs import RunAggregate
from .values import AdapterSnapshot, ChangeType, ExecutionBudget, RunSnapshot, RunState

__all__ = [
    "AdapterSnapshot",
    "ChangeType",
    "ExecutionBudget",
    "M03DomainError",
    "PublicationDecision",
    "PublicationGates",
    "RunAggregate",
    "RunSnapshot",
    "RunState",
    "StructuralDiff",
    "canonical_json",
    "canonical_structure",
    "classify",
    "decide_publication",
    "fingerprint",
]
