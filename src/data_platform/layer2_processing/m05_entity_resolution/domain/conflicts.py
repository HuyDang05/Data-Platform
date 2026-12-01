"""Conflict classification with fatal precedence."""

from dataclasses import dataclass

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import ConflictSeverity

from .canonicalization import digest


@dataclass(frozen=True, slots=True)
class Conflict:
    code: str
    severity: ConflictSeverity
    evidence_root: str


def assess(
    *,
    trusted_identifier_conflict: bool = False,
    incompatible_type: bool = False,
    impossible_temporal: bool = False,
    trusted_source_conflict: bool = False,
    evidence_roots: dict[str, str] | None = None,
    rule_version: str = "1.0",
) -> tuple[Conflict, ...]:
    checks = (
        (trusted_identifier_conflict, "TRUSTED_IDENTIFIER_CONFLICT", ConflictSeverity.FATAL),
        (incompatible_type, "INCOMPATIBLE_ENTITY_TYPE", ConflictSeverity.FATAL),
        (impossible_temporal, "IMPOSSIBLE_TEMPORAL_RELATION", ConflictSeverity.FATAL),
        (trusted_source_conflict, "TRUSTED_SOURCE_CONFLICT", ConflictSeverity.REVIEWABLE),
    )
    roots = evidence_roots or {}
    return tuple(
        Conflict(
            code,
            severity,
            roots.get(code) or digest("conflict-evidence", [code, rule_version]),
        )
        for enabled, code, severity in checks
        if enabled
    )


def highest_severity(conflicts: tuple[Conflict, ...]) -> ConflictSeverity:
    values = {item.severity for item in conflicts}
    if ConflictSeverity.FATAL in values:
        return ConflictSeverity.FATAL
    if ConflictSeverity.REVIEWABLE in values:
        return ConflictSeverity.REVIEWABLE
    return ConflictSeverity.NONE


__all__ = ["Conflict", "assess", "highest_severity"]
