"""Framework-free L3-M03 domain."""

from .errors import GraphDomainError, GraphErrorCode
from .identities import *  # noqa: F403
from .integrity import ReplayDecision, canonical_json, classify_replay, graph_root
from .mappings import SemanticMapping, SemanticProjection, deduplicate_upstream_relations
from .membership import MembershipState, ScopeProjection
from .queries import Direction, QueryBounds, QueryFamily, ordering_key
from .relations import (
    ALLOWED_ENDPOINTS,
    DirectedRelation,
    EntityType,
    RelationType,
    validate_endpoints,
)

__all__ = [
    "ALLOWED_ENDPOINTS",
    "DirectedRelation",
    "Direction",
    "EntityType",
    "GraphDomainError",
    "GraphErrorCode",
    "MembershipState",
    "QueryBounds",
    "QueryFamily",
    "RelationType",
    "ReplayDecision",
    "ScopeProjection",
    "SemanticMapping",
    "SemanticProjection",
    "canonical_json",
    "classify_replay",
    "deduplicate_upstream_relations",
    "graph_root",
    "ordering_key",
    "validate_endpoints",
]
