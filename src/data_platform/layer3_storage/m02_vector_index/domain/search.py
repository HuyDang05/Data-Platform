"""Search policy (BR07/BR08): tenant, role, scope, history pin, classification and query checks."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .errors import Forbidden, QueryInvalid
from .lexical import LexicalProfile

READER_ROLES = frozenset(
    {"retrieval-reader", "vector-reader", "analyst", "vector-auditor", "admin"}
)
HISTORY_ROLES = frozenset({"vector-auditor", "admin"})
SENSITIVE_SCOPE = "pii"
_ALL_CLASSIFICATIONS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")
QUERY_NORM_TOLERANCE = 1e-3


@dataclass(frozen=True, slots=True)
class SearchGrant:
    """Classifications the principal may see; filters can only narrow this set."""

    classifications: tuple[str, ...]
    historical: bool


def authorize_search(
    *,
    roles: tuple[str, ...],
    data_scopes: tuple[str, ...],
    purpose_code: str,
    scope_key: str,
    pinned: bool,
) -> SearchGrant:
    """Deny without revealing whether the scope, manifest or chunk exists."""
    if not READER_ROLES.intersection(roles) or not purpose_code:
        raise Forbidden()
    if scope_key not in data_scopes:
        raise Forbidden()
    if pinned and not HISTORY_ROLES.intersection(roles):
        raise Forbidden()
    visible = tuple(
        level
        for level in _ALL_CLASSIFICATIONS
        if level in {"PUBLIC", "INTERNAL"} or SENSITIVE_SCOPE in data_scopes
    )
    return SearchGrant(visible, pinned)


def effective_classifications(grant: SearchGrant, requested: tuple[str, ...]) -> tuple[str, ...]:
    if not requested:
        return grant.classifications
    return tuple(level for level in grant.classifications if level in requested)


def validate_dense_query(values: tuple[float, ...], dimension: int) -> None:
    if len(values) != dimension or any(not math.isfinite(value) for value in values):
        raise QueryInvalid()
    if abs(math.sqrt(sum(value * value for value in values)) - 1.0) > QUERY_NORM_TOLERANCE:
        raise QueryInvalid("dense query must be L2-normalized under the pinned profile")


def validate_lexical_query(
    weights: tuple[tuple[int, float], ...], profile: LexicalProfile, vocabulary_root: str
) -> dict[int, float]:
    """Prepared query weights under the exact vocabulary; no tokenization happens here."""
    if vocabulary_root != profile.vocabulary_root:
        raise QueryInvalid("lexical query was prepared under another vocabulary")
    query: dict[int, float] = {}
    for term, weight in weights:
        if term in query or not 0 <= term < profile.dimension:
            raise QueryInvalid()
        if not math.isfinite(weight) or weight <= 0:
            raise QueryInvalid()
        query[term] = weight
    if not query:
        raise QueryInvalid()
    return query


__all__ = [
    "HISTORY_ROLES",
    "QUERY_NORM_TOLERANCE",
    "READER_ROLES",
    "SENSITIVE_SCOPE",
    "SearchGrant",
    "authorize_search",
    "effective_classifications",
    "validate_dense_query",
    "validate_lexical_query",
]
