"""Deterministic decision gate and exact review binding."""

from dataclasses import dataclass

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    ConflictSeverity,
    DecisionZone,
)

from .canonicalization import digest
from .conflicts import Conflict, highest_severity
from .scoring import Thresholds, classify


@dataclass(frozen=True, slots=True)
class Decision:
    candidate_id: str
    candidate_version: int
    zone: DecisionZone
    score_bp: int
    reason_codes: tuple[str, ...]
    checksum: str


def decide(
    candidate_id: str,
    candidate_version: int,
    score_bp: int,
    conflicts: tuple[Conflict, ...],
    thresholds: Thresholds,
    *,
    minimum_evidence: bool,
) -> Decision:
    severity = highest_severity(conflicts)
    zone = classify(score_bp, thresholds)
    reasons: list[str] = []
    if severity == ConflictSeverity.FATAL:
        zone, reasons = DecisionZone.NO_LINK, ["FATAL_CONFLICT"]
    elif severity == ConflictSeverity.REVIEWABLE and zone == DecisionZone.AUTO_LINK:
        zone, reasons = DecisionZone.NEEDS_REVIEW, ["REVIEWABLE_CONFLICT"]
    if not minimum_evidence and zone == DecisionZone.AUTO_LINK:
        zone, reasons = DecisionZone.NEEDS_REVIEW, ["MINIMUM_EVIDENCE_NOT_MET"]
    if score_bp >= thresholds.auto_link_bp and not thresholds.auto_link_enabled and not reasons:
        reasons.append("AUTO_LINK_NOT_PROMOTED")
    payload = [
        candidate_id,
        candidate_version,
        score_bp,
        zone,
        reasons,
        conflicts,
        thresholds.checksum,
    ]
    return Decision(
        candidate_id, candidate_version, zone, score_bp, tuple(reasons), digest("decision", payload)
    )


def review_binding(
    candidate_id: str,
    candidate_version: int,
    member_ids: tuple[str, ...],
    feature_root: str,
    conflict_root: str,
    threshold_root: str,
) -> str:
    return digest(
        "review-binding",
        [
            candidate_id,
            candidate_version,
            tuple(sorted(member_ids)),
            feature_root,
            conflict_root,
            threshold_root,
        ],
    )


__all__ = ["Decision", "decide", "review_binding"]
