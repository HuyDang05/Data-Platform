"""Framework-free quality rule and bundle invariants."""

from dataclasses import dataclass
from enum import StrEnum


class Dimension(StrEnum):
    COMPLETENESS = "COMPLETENESS"
    VALIDITY_SCHEMA = "VALIDITY_SCHEMA"
    CONSISTENCY_REFERENTIAL = "CONSISTENCY_REFERENTIAL"
    UNIQUENESS = "UNIQUENESS"
    TIMELINESS = "TIMELINESS"
    EVIDENCE_SUPPORT = "EVIDENCE_SUPPORT"
    LINEAGE = "LINEAGE"
    POLICY_CONFIDENCE = "POLICY_CONFIDENCE"


class WaiverPolicy(StrEnum):
    NEVER = "NEVER"
    AUTHORIZED_REVIEW = "AUTHORIZED_REVIEW"


@dataclass(frozen=True, slots=True)
class QualityRule:
    rule_id: str
    version: int
    checksum: str
    dimension: Dimension
    blocking: bool
    waiver_policy: WaiverPolicy
    weight: int = 1

    def __post_init__(self) -> None:
        if not self.rule_id or self.version < 1 or self.weight < 1:
            raise ValueError("invalid quality rule")


@dataclass(frozen=True, slots=True)
class RuleBundle:
    bundle_id: str
    version: int
    checksum: str
    rules: tuple[QualityRule, ...]

    def __post_init__(self) -> None:
        identities = [(item.rule_id, item.version) for item in self.rules]
        if not self.rules or len(set(identities)) != len(identities):
            raise ValueError("rule bundle must be non-empty and unique")


__all__ = ["Dimension", "QualityRule", "RuleBundle", "WaiverPolicy"]
