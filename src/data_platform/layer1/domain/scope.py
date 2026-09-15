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


class CandidateType(StrEnum):
    PDF = "PDF"


class ObjectType(StrEnum):
    TABLE = "TABLE"
    VIEW = "VIEW"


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


DiscoveryScopeLike = DiscoveryScope | FileDiscoveryScope
