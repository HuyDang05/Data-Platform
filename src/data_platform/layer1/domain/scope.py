"""Versioned discovery scope rules."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4


class ScopeEffect(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"


class ScopeKind(StrEnum):
    RELATIONAL = "RELATIONAL"
    FILE_PATH = "FILE_PATH"
    API_OPERATION = "API_OPERATION"
    MCP_CAPABILITY = "MCP_CAPABILITY"


class CandidateType(StrEnum):
    PDF = "PDF"


class ObjectType(StrEnum):
    TABLE = "TABLE"
    VIEW = "VIEW"


class CapabilityKind(StrEnum):
    RESOURCE = "RESOURCE"
    RESOURCE_TEMPLATE = "RESOURCE_TEMPLATE"
    TOOL = "TOOL"


def _glob_expression(pattern: str) -> re.Pattern[str]:
    expression: list[str] = ["^"]
    escaped = False
    for character in pattern:
        if escaped:
            expression.append(re.escape(character))
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "*":
            expression.append(".*")
        elif character == "?":
            expression.append(".")
        else:
            expression.append(re.escape(character))
    if escaped:
        expression.append(re.escape("\\"))
    expression.append("$")
    return re.compile("".join(expression))


@dataclass(frozen=True, slots=True)
class ScopeRule:
    effect: ScopeEffect
    schema_pattern: str
    object_pattern: str
    object_types: tuple[ObjectType, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.schema_pattern) <= 128:
            raise ValueError("schema pattern must contain 1-128 characters")
        if not 1 <= len(self.object_pattern) <= 128:
            raise ValueError("object pattern must contain 1-128 characters")
        if not self.object_types or len(self.object_types) != len(set(self.object_types)):
            raise ValueError("object types must be non-empty and unique")

    def matches(self, schema_name: str, object_name: str, object_type: ObjectType) -> bool:
        return (
            object_type in self.object_types
            and _glob_expression(self.schema_pattern).fullmatch(schema_name) is not None
            and _glob_expression(self.object_pattern).fullmatch(object_name) is not None
        )

    def canonical(self) -> dict[str, object]:
        return {
            "effect": self.effect.value,
            "schema_pattern": self.schema_pattern,
            "object_pattern": self.object_pattern,
            "object_types": sorted(item.value for item in self.object_types),
        }


def scope_fingerprint(rules: tuple[ScopeRule, ...]) -> str:
    canonical = sorted(
        (rule.canonical() for rule in rules),
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class DiscoveryScope:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    rules: tuple[ScopeRule, ...]
    fingerprint: str
    created_by: str
    created_at: datetime

    @property
    def scope_kind(self) -> ScopeKind:
        return ScopeKind.RELATIONAL

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        rules: tuple[ScopeRule, ...],
        created_by: str,
        created_at: datetime,
        scope_id: UUID | None = None,
    ) -> DiscoveryScope:
        if version_number < 1:
            raise ValueError("scope version must be positive")
        if not any(rule.effect is ScopeEffect.ALLOW for rule in rules):
            raise ValueError("discovery scope requires at least one allow rule")
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return cls(
            id=scope_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            rules=rules,
            fingerprint=scope_fingerprint(rules),
            created_by=created_by,
            created_at=created_at,
        )

    def includes(self, schema_name: str, object_name: str, object_type: ObjectType) -> bool:
        matching = tuple(
            rule for rule in self.rules if rule.matches(schema_name, object_name, object_type)
        )
        return any(rule.effect is ScopeEffect.ALLOW for rule in matching) and not any(
            rule.effect is ScopeEffect.DENY for rule in matching
        )


def _validate_relative_path(value: str, field: str) -> None:
    if not value or value.startswith(("/", "\\")) or "\x00" in value or "//" in value:
        raise ValueError(f"{field} must be a non-empty relative object path")
    if len(value.encode("utf-8")) > 1024:
        raise ValueError(f"{field} must not exceed 1024 UTF-8 bytes")
    if any(segment in {".", ".."} for segment in value.split("/")):
        raise ValueError(f"{field} must not contain traversal segments")


@dataclass(frozen=True, slots=True)
class FileScopeRule:
    effect: ScopeEffect
    path_pattern: str
    candidate_type: CandidateType = CandidateType.PDF

    def __post_init__(self) -> None:
        _validate_relative_path(self.path_pattern, "path_pattern")

    def matches(self, relative_path: str) -> bool:
        _validate_relative_path(relative_path, "relative_path")
        return _glob_expression(self.path_pattern).fullmatch(relative_path) is not None

    def canonical(self) -> dict[str, str]:
        return {
            "effect": self.effect.value,
            "path_pattern": self.path_pattern,
            "candidate_type": self.candidate_type.value,
        }


def file_scope_fingerprint(rules: tuple[FileScopeRule, ...]) -> str:
    canonical_rules = sorted(
        (rule.canonical() for rule in rules),
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )
    encoded = json.dumps(
        [ScopeKind.FILE_PATH.value, canonical_rules],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class FileDiscoveryScope:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    rules: tuple[FileScopeRule, ...]
    fingerprint: str
    created_by: str
    created_at: datetime

    @property
    def scope_kind(self) -> ScopeKind:
        return ScopeKind.FILE_PATH

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        rules: tuple[FileScopeRule, ...],
        created_by: str,
        created_at: datetime,
        scope_id: UUID | None = None,
    ) -> FileDiscoveryScope:
        if version_number < 1:
            raise ValueError("scope version must be positive")
        if not any(rule.effect is ScopeEffect.ALLOW for rule in rules):
            raise ValueError("discovery scope requires at least one allow rule")
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return cls(
            id=scope_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            rules=rules,
            fingerprint=file_scope_fingerprint(rules),
            created_by=created_by,
            created_at=created_at,
        )

    def includes(self, relative_path: str, candidate_type: CandidateType) -> bool:
        matching = tuple(
            rule
            for rule in self.rules
            if rule.candidate_type is candidate_type and rule.matches(relative_path)
        )
        return any(rule.effect is ScopeEffect.ALLOW for rule in matching) and not any(
            rule.effect is ScopeEffect.DENY for rule in matching
        )


@dataclass(frozen=True, slots=True)
class CapabilityScopeRule:
    """Provider-neutral rule envelope refined by REST/MCP story phases."""

    effect: ScopeEffect
    path_pattern: str | None = None
    methods: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    capability_kinds: tuple[CapabilityKind, ...] = ()
    identity_pattern: str | None = None

    def __post_init__(self) -> None:
        if not any(
            (
                self.path_pattern,
                self.methods,
                self.tags,
                self.capability_kinds,
                self.identity_pattern,
            )
        ):
            raise ValueError("capability scope rule requires at least one selector")
        if self.path_pattern is not None and not 1 <= len(self.path_pattern) <= 2048:
            raise ValueError("path pattern must contain 1-2048 characters")
        if self.identity_pattern is not None and not 1 <= len(self.identity_pattern) <= 4096:
            raise ValueError("identity pattern must contain 1-4096 characters")
        if len(self.methods) != len(set(self.methods)) or any(
            method != method.upper() for method in self.methods
        ):
            raise ValueError("HTTP methods must be unique uppercase values")
        if len(self.tags) != len(set(self.tags)):
            raise ValueError("tags must be unique")
        if len(self.capability_kinds) != len(set(self.capability_kinds)):
            raise ValueError("capability kinds must be unique")

    def matches_operation(self, method: str, path: str, tags: tuple[str, ...] = ()) -> bool:
        if (
            self.path_pattern is not None
            and _glob_expression(self.path_pattern).fullmatch(path) is None
        ):
            return False
        if self.methods and method not in self.methods:
            return False
        return not self.tags or any(tag in self.tags for tag in tags)

    def matches_capability(self, kind: CapabilityKind, identity: str) -> bool:
        if (
            (self.path_pattern is not None or self.methods or self.tags)
            and not self.capability_kinds
            and self.identity_pattern is None
        ):
            return False
        if self.capability_kinds and kind not in self.capability_kinds:
            return False
        if self.identity_pattern is None:
            return True
        return _glob_expression(self.identity_pattern).fullmatch(identity) is not None

    def canonical(self) -> dict[str, object]:
        return {
            "effect": self.effect.value,
            "path_pattern": self.path_pattern,
            "methods": sorted(self.methods),
            "tags": sorted(self.tags),
            "capability_kinds": sorted(item.value for item in self.capability_kinds),
            "identity_pattern": self.identity_pattern,
        }


def capability_scope_fingerprint(
    scope_kind: ScopeKind,
    rules: tuple[CapabilityScopeRule, ...],
) -> str:
    if scope_kind not in {ScopeKind.API_OPERATION, ScopeKind.MCP_CAPABILITY}:
        raise ValueError("capability scope kind is invalid")
    canonical = sorted(
        (rule.canonical() for rule in rules),
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )
    encoded = json.dumps(
        [scope_kind.value, canonical],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class CapabilityDiscoveryScope:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    scope_kind: ScopeKind
    rules: tuple[CapabilityScopeRule, ...]
    fingerprint: str
    created_by: str
    created_at: datetime

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        scope_kind: ScopeKind,
        rules: tuple[CapabilityScopeRule, ...],
        created_by: str,
        created_at: datetime,
        scope_id: UUID | None = None,
    ) -> CapabilityDiscoveryScope:
        if version_number < 1:
            raise ValueError("scope version must be positive")
        if scope_kind not in {ScopeKind.API_OPERATION, ScopeKind.MCP_CAPABILITY}:
            raise ValueError("capability scope kind is invalid")
        if not any(rule.effect is ScopeEffect.ALLOW for rule in rules):
            raise ValueError("discovery scope requires at least one allow rule")
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return cls(
            id=scope_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            scope_kind=scope_kind,
            rules=rules,
            fingerprint=capability_scope_fingerprint(scope_kind, rules),
            created_by=created_by,
            created_at=created_at,
        )

    def includes(self, method: str, path: str, tags: tuple[str, ...] = ()) -> bool:
        if self.scope_kind is not ScopeKind.API_OPERATION:
            raise ValueError("API operation inclusion requires API_OPERATION scope")
        matching = tuple(rule for rule in self.rules if rule.matches_operation(method, path, tags))
        return any(rule.effect is ScopeEffect.ALLOW for rule in matching) and not any(
            rule.effect is ScopeEffect.DENY for rule in matching
        )

    def includes_capability(self, kind: CapabilityKind, identity: str) -> bool:
        if self.scope_kind is not ScopeKind.MCP_CAPABILITY:
            raise ValueError("MCP capability inclusion requires MCP_CAPABILITY scope")
        matching = tuple(
            rule for rule in self.rules if rule.matches_capability(kind, identity)
        )
        return any(rule.effect is ScopeEffect.ALLOW for rule in matching) and not any(
            rule.effect is ScopeEffect.DENY for rule in matching
        )


ApiOperationScope = CapabilityDiscoveryScope
McpCapabilityScope = CapabilityDiscoveryScope

DiscoveryScopeLike = DiscoveryScope | FileDiscoveryScope | CapabilityDiscoveryScope
