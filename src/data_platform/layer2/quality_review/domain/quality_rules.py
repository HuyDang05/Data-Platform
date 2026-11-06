"""Canonical QR-001..QR-016 registry and execution-phase metadata."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class RuleDescriptor:
    rule_id: str
    name: str
    phase: Literal["CONTENT", "RECEIPT"]
    evidence_roles: tuple[str, ...]
    never_waive: bool


_NAMES = (
    "SCHEMA_VALID",
    "INPUT_BINDING",
    "EVIDENCE_RESOLVABLE",
    "SUPPORT_AND_CONDITIONS",
    "ENTITY_REFERENTIAL_INTEGRITY",
    "TEMPORAL_POLICY",
    "ACL_AND_PII",
    "CHUNK_COVERAGE",
    "VECTOR_INTEGRITY",
    "LINEAGE_COMPLETE",
    "UNIQUE_EFFECTS",
    "REQUIRED_COMPLETENESS",
    "CONFIDENCE_ACCEPTANCE",
    "TIMELINESS_AND_VALUES",
    "REVIEW_EFFECTS_COMPLETE",
    "MANIFEST_RECEIPTS",
)
RULES = tuple(
    RuleDescriptor(
        rule_id=f"QR-{index:03d}",
        name=name,
        phase="RECEIPT" if index == 16 else "CONTENT",
        evidence_roles=("PUBLICATION_RECEIPT",) if index == 16 else ("QUALITY_EVIDENCE",),
        never_waive=index in {1, 2, 7, 10, 12, 15, 16},
    )
    for index, name in enumerate(_NAMES, start=1)
)
RULE_IDS = {item.rule_id: item.name for item in RULES}
CONTENT_RULE_IDS = frozenset(item.rule_id for item in RULES if item.phase == "CONTENT")
RECEIPT_RULE_IDS = frozenset(item.rule_id for item in RULES if item.phase == "RECEIPT")

if len(RULE_IDS) != 16:
    raise RuntimeError("minimum M08 rule registry must contain sixteen rules")

__all__ = ["CONTENT_RULE_IDS", "RECEIPT_RULE_IDS", "RULES", "RULE_IDS", "RuleDescriptor"]
