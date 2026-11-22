"""Framework-free immutable values and finite graph budgets."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


def nonempty(value: str, name: str) -> None:
    if not value or value.strip() != value or len(value) > 512:
        raise ValueError(f"{name} is invalid")


def checksum(value: str, name: str) -> None:
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


class EntityType(StrEnum):
    CUSTOMER = "CUSTOMER"
    ORDER = "ORDER"
    TICKET_COMPLAINT = "TICKET_COMPLAINT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"


class RelationType(StrEnum):
    PLACED = "PLACED"
    RAISED_BY = "RAISED_BY"
    CONCERNS_ORDER = "CONCERNS_ORDER"
    MENTIONS = "MENTIONS"
    COREFERS_WITH = "COREFERS_WITH"
    MENTIONS_POLICY = "MENTIONS_POLICY"


class Direction(StrEnum):
    OUTGOING = "OUTGOING"
    INCOMING = "INCOMING"
    BOTH = "BOTH"


class QueryFamily(StrEnum):
    NEIGHBORS = "NEIGHBORS"
    PATH = "PATH"


class Necessity(StrEnum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"


class SelectorMode(StrEnum):
    CURRENT = "CURRENT"
    PINNED_MANIFEST = "PINNED_MANIFEST"


class MembershipState(StrEnum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"


class TraversalOrientation(StrEnum):
    FORWARD = "FORWARD"
    REVERSE = "REVERSE"


class EvidenceCompleteness(StrEnum):
    COMPLETE = "COMPLETE"
    NODE_POINTERS_ONLY = "NODE_POINTERS_ONLY"
    EDGE_POINTER_MISSING = "EDGE_POINTER_MISSING"
    LINEAGE_PENDING = "LINEAGE_PENDING"


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: str
    checksum: str

    def __post_init__(self) -> None:
        nonempty(self.id, "versioned reference id")
        nonempty(self.version, "versioned reference version")
        checksum(self.checksum, "versioned reference checksum")


@dataclass(frozen=True, slots=True)
class Authorization:
    principal_id: str
    organization_id: str
    roles: tuple[str, ...]
    purpose_code: str
    policy: VersionRef
    permitted_scope_keys: tuple[str, ...]
    obligation_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        nonempty(self.principal_id, "principal_id")
        nonempty(self.organization_id, "organization_id")
        nonempty(self.purpose_code, "purpose_code")
        if not self.roles or len(self.roles) != len(set(self.roles)):
            raise ValueError("roles must be non-empty and unique")
        if not self.permitted_scope_keys or len(self.permitted_scope_keys) != len(
            set(self.permitted_scope_keys)
        ):
            raise ValueError("permitted scopes must be non-empty and unique")
        if len(self.obligation_codes) != len(set(self.obligation_codes)):
            raise ValueError("obligations must be unique")


@dataclass(frozen=True, slots=True)
class Anchor:
    entity_type: EntityType
    stable_id: str

    def __post_init__(self) -> None:
        nonempty(self.stable_id, "stable_id")


@dataclass(frozen=True, slots=True)
class Directive:
    query_family: QueryFamily
    anchor: Anchor
    target: Anchor | None
    entity_types: tuple[EntityType, ...]
    relation_types: tuple[RelationType, ...]
    direction: Direction

    def __post_init__(self) -> None:
        if self.query_family is QueryFamily.NEIGHBORS and self.target is not None:
            raise ValueError("NEIGHBORS cannot carry a target")
        if self.query_family is QueryFamily.PATH and self.target is None:
            raise ValueError("PATH requires a target")
        if not self.entity_types or len(self.entity_types) != len(set(self.entity_types)):
            raise ValueError("entity allowlist must be non-empty and unique")
        if not self.relation_types or len(self.relation_types) != len(set(self.relation_types)):
            raise ValueError("relation allowlist must be non-empty and unique")
        if self.anchor.entity_type not in self.entity_types:
            raise ValueError("anchor type is outside the entity allowlist")
        if self.target is not None and self.target.entity_type not in self.entity_types:
            raise ValueError("target type is outside the entity allowlist")


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    max_depth: int
    limit: int
    timeout_ms: int
    remaining_deadline_ms: int
    max_transient_retries: int
    cursor: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.max_depth <= 3:
            raise ValueError("max_depth must be in 1..3")
        if not 1 <= self.limit <= 100:
            raise ValueError("limit must be in 1..100")
        if not 10 <= self.timeout_ms <= 5000:
            raise ValueError("timeout_ms must be in 10..5000")
        if self.remaining_deadline_ms < 1:
            raise ValueError("remaining deadline must be positive")
        if not 0 <= self.max_transient_retries <= 2:
            raise ValueError("max_transient_retries must be in 0..2")
        if self.cursor is not None and len(self.cursor) > 4096:
            raise ValueError("cursor is too long")


__all__ = [
    "Anchor",
    "Authorization",
    "Direction",
    "Directive",
    "EntityType",
    "EvidenceCompleteness",
    "ExecutionBudget",
    "MembershipState",
    "Necessity",
    "QueryFamily",
    "RelationType",
    "SelectorMode",
    "TraversalOrientation",
    "VersionRef",
    "checksum",
    "nonempty",
]
