"""Framework-free domain for L4-M07."""

from .assertions import Assertion, RedactionAddress, SupportLink, render_statement
from .canonicalization import deduplicate, validate_support
from .conflicts import ConflictGroup
from .errors import CompositionError, ReasonCode
from .evidence import CanonicalEvidence
from .fingerprint import canonical_json, namespaced_sha256
from .identity import EvidenceIdentity
from .status import DecisionInputs, decide
from .values import FieldState, RetrievalScoreSet, TypedField, VersionRef

__all__ = [
    "Assertion",
    "CanonicalEvidence",
    "CompositionError",
    "ConflictGroup",
    "DecisionInputs",
    "EvidenceIdentity",
    "FieldState",
    "ReasonCode",
    "RedactionAddress",
    "RetrievalScoreSet",
    "SupportLink",
    "TypedField",
    "VersionRef",
    "canonical_json",
    "decide",
    "deduplicate",
    "namespaced_sha256",
    "render_statement",
    "validate_support",
]
