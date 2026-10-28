"""Framework-free L2-M04 domain."""


from .bindings import input_binding_digest, policy_binding_digest, semantic_effect_key
from .canonicalization import CANONICALIZATION_VERSION, canonical_bytes, checksum
from .checkpoints import assert_successor, checkpoint_checksum, record_checkpoint
from .duplicates import DuplicateCandidate, DuplicateGroup, group_candidates
from .errors import BindingMismatch, BoundExceeded, NormalizationError
from .lineage import build_event, build_lineage
from .mapping import MappingDecision, map_enum, select_rule
from .normalizers import NormalizationOutcome, Transformation
from .sessions import NormalizationSession, SessionState
from .values import ClassifiedValue, classify

__all__ = [
    "CANONICALIZATION_VERSION",
    "BindingMismatch",
    "BoundExceeded",
    "ClassifiedValue",
    "DuplicateCandidate",
    "DuplicateGroup",
    "MappingDecision",
    "NormalizationError",
    "NormalizationOutcome",
    "NormalizationSession",
    "SessionState",
    "Transformation",
    "assert_successor",
    "build_event",
    "build_lineage",
    "canonical_bytes",
    "checkpoint_checksum",
    "checksum",
    "classify",
    "group_candidates",
    "input_binding_digest",
    "map_enum",
    "policy_binding_digest",
    "record_checkpoint",
    "select_rule",
    "semantic_effect_key",
]
