"""Immutable semantic artifacts and successor rules."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .confidence import Confidence, Disposition, decide
from .identifiers import SemanticIdentity
from .subjects import ExactSubject, SemanticValue


class ArtifactKind(StrEnum):
    METADATA = "SEMANTIC_METADATA"
    ENRICHMENT_VALUE = "ENRICHMENT_VALUE"
    MENTION = "ENTITY_MENTION"
    CLAIM = "SEMANTIC_CLAIM"
    RELATION = "RELATIONSHIP_CLAIM"
    ASSESSMENT = "DERIVED_ASSESSMENT"


@dataclass(frozen=True, slots=True)
class SemanticArtifact:
    identity: SemanticIdentity
    subject: ExactSubject
    kind: ArtifactKind
    semantic_key: str
    value: SemanticValue
    evidence_ids: tuple[str, ...]
    evidence_root: str
    support_coverage_bp: int
    confidence: Confidence
    disposition: Disposition
    artifact_checksum: str
    machine_score_bp: int
    applied_review_receipt_id: str | None = None

    def __post_init__(self) -> None:
        if self.identity.organization_id != self.subject.organization_id:
            raise ValueError("artifact subject organization mismatch")
        if not self.semantic_key or not self.evidence_ids:
            raise ValueError("semantic key and evidence are required")
        if len(self.evidence_ids) > 32 or len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("evidence references must be unique and bounded")
        if any(len(value) != 64 for value in (self.evidence_root, self.artifact_checksum)):
            raise ValueError("artifact roots/checksum must be SHA-256")
        if self.machine_score_bp != self.confidence.decision_score_bp:
            raise ValueError("machine score must retain the original decision score")
        expected = decide(
            self.confidence,
            support_coverage_bp=self.support_coverage_bp,
            promotion_valid=self.confidence.calibration.value == "CALIBRATED",
        )
        if self.applied_review_receipt_id is None and self.disposition != expected:
            raise ValueError("machine disposition does not match confidence gates")


def reviewed_successor(
    artifact: SemanticArtifact,
    *,
    artifact_id: str,
    artifact_checksum: str,
    receipt_id: str,
    disposition: Disposition,
    value: SemanticValue | None = None,
) -> SemanticArtifact:
    if not receipt_id:
        raise ValueError("review successor requires an applied receipt")
    identity = SemanticIdentity(
        organization_id=artifact.identity.organization_id,
        logical_id=artifact.identity.logical_id,
        artifact_id=artifact_id,
        version=artifact.identity.version + 1,
        predecessor_id=artifact.identity.artifact_id,
    )
    return replace(
        artifact,
        identity=identity,
        value=artifact.value if value is None else value,
        disposition=disposition,
        artifact_checksum=artifact_checksum,
        applied_review_receipt_id=receipt_id,
    )


__all__ = ["ArtifactKind", "SemanticArtifact", "reviewed_successor"]
