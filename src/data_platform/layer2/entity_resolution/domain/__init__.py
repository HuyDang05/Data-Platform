"""Framework-free deterministic entity-resolution domain."""

from .bindings import binding_digest, require_binding, semantic_effect_key
from .blocking import BlockHit, CandidateSeed, generate_candidates, keyed_block_digest
from .canonicalization import canonical_json, canonical_pair, digest, round_half_even
from .checkpoints import Checkpoint, advance
from .conflicts import Conflict, assess, highest_severity
from .decisions import Decision, decide, review_binding
from .entities import EntitySnapshot, add_member, allocate_entity, snapshot
from .errors import EntityResolutionError, ErrorCode
from .evaluation import Metrics, evaluate, promotable
from .features import Feature, aggregate, edit_similarity, token_overlap
from .relations import validate_relation
from .scoring import Thresholds, classify
from .sessions import ResolutionSession, SessionState, freeze
from .supersession import validate_supersession
from .survivorship import AttributeEvidence, SurvivingAttribute, select_attribute
from .transitions import Transition, build_transition

__all__ = [
    "AttributeEvidence",
    "BlockHit",
    "CandidateSeed",
    "Checkpoint",
    "Conflict",
    "Decision",
    "EntityResolutionError",
    "EntitySnapshot",
    "ErrorCode",
    "Feature",
    "Metrics",
    "ResolutionSession",
    "SessionState",
    "SurvivingAttribute",
    "Thresholds",
    "Transition",
    "add_member",
    "advance",
    "aggregate",
    "allocate_entity",
    "assess",
    "binding_digest",
    "build_transition",
    "canonical_json",
    "canonical_pair",
    "classify",
    "decide",
    "digest",
    "edit_similarity",
    "evaluate",
    "freeze",
    "generate_candidates",
    "highest_severity",
    "keyed_block_digest",
    "promotable",
    "require_binding",
    "review_binding",
    "round_half_even",
    "select_attribute",
    "semantic_effect_key",
    "snapshot",
    "token_overlap",
    "validate_relation",
    "validate_supersession",
]
