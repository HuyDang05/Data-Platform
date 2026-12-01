"""Claim-specific completeness rules and M07 decisions."""

from dataclasses import dataclass
from enum import StrEnum

from .lineage import SourceLocator, VerifiedLineageEdge, VerifiedLineageNode
from .references import ExactReference
from .values import VersionRef


class Completeness(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    MISSING = "MISSING"


MANDATORY_LINKS = {
    "PDF_CITATION": frozenset({"ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR"}),
    "MONGO_RECORD": frozenset({"ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE"}),
    "SEMANTIC_FACT": frozenset({"ARTIFACT", "MEMBERSHIP", "EVIDENCE_ROOT", "ACCEPTED"}),
    "VECTOR_CHUNK": frozenset({"ARTIFACT", "MEMBERSHIP", "CITATION_MAP", "SOURCE_REFERENCE"}),
    "GRAPH_NODE": frozenset({"MEMBERSHIP", "NODE_EVIDENCE"}),
    "GRAPH_RELATION": frozenset({"MEMBERSHIP", "RELATION_EVIDENCE"}),
    "CATALOG_METADATA": frozenset({"MEMBERSHIP", "AUTHORIZED_PROJECTION"}),
}


@dataclass(frozen=True, slots=True)
class CompletenessDecision:
    completeness: Completeness
    missing_link_codes: tuple[str, ...]
    m07_instruction: str


@dataclass(frozen=True, slots=True)
class EvidenceChain:
    chain_id: str
    anchor: ExactReference
    claim_kind: str
    rule_profile: VersionRef
    nodes: tuple[VerifiedLineageNode, ...]
    edges: tuple[VerifiedLineageEdge, ...]
    locator: SourceLocator | None
    decision: CompletenessDecision


def decide_completeness(
    claim_kind: str,
    verified_link_codes: tuple[str, ...],
    optional_missing: tuple[str, ...] = (),
    required_broken: tuple[str, ...] = (),
) -> CompletenessDecision:
    required = MANDATORY_LINKS[claim_kind]
    missing = sorted((required - set(verified_link_codes)) | set(required_broken))
    if missing:
        return CompletenessDecision(
            Completeness.MISSING, tuple(missing), "DO_NOT_SUPPORT_ASSERTION"
        )
    gaps = tuple(sorted(set(optional_missing)))
    if gaps:
        return CompletenessDecision(Completeness.PARTIAL, gaps, "USE_PARTIAL_TRACE")
    return CompletenessDecision(Completeness.COMPLETE, (), "USE_COMPLETE_SUPPORT")


__all__ = [
    "MANDATORY_LINKS",
    "Completeness",
    "CompletenessDecision",
    "EvidenceChain",
    "decide_completeness",
]
