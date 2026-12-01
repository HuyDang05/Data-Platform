"""SEMCONF-1 and disposition rules."""

from dataclasses import dataclass
from enum import StrEnum


class CalibrationState(StrEnum):
    CALIBRATED = "CALIBRATED"
    UNCALIBRATED = "UNCALIBRATED"
    REVIEW_ONLY = "REVIEW_ONLY"


class Disposition(StrEnum):
    ACCEPTED = "ACCEPTED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REJECTED = "REJECTED"


@dataclass(frozen=True, slots=True)
class Confidence:
    processor_bp: int = 7000
    evidence_bp: int = 0
    source_bp: int = 5000
    consistency_bp: int = 0
    calibration: CalibrationState = CalibrationState.UNCALIBRATED

    def __post_init__(self) -> None:
        if any(
            component < 0 or component > 10000
            for component in (
                self.processor_bp,
                self.evidence_bp,
                self.source_bp,
                self.consistency_bp,
            )
        ):
            raise ValueError("confidence components must be basis points")

    @property
    def raw_score_bp(self) -> int:
        return (
            40 * self.processor_bp
            + 30 * self.evidence_bp
            + 15 * self.source_bp
            + 15 * self.consistency_bp
        ) // 100

    @property
    def decision_score_bp(self) -> int:
        if self.calibration == CalibrationState.CALIBRATED:
            return self.raw_score_bp
        return min(self.raw_score_bp, 8999)


def decide(
    confidence: Confidence,
    *,
    support_coverage_bp: int,
    hard_failure: bool = False,
    open_conflict: bool = False,
    promotion_valid: bool = False,
) -> Disposition:
    if hard_failure or support_coverage_bp < 0 or support_coverage_bp > 10000:
        return Disposition.REJECTED
    score = confidence.decision_score_bp
    if score < 7000:
        return Disposition.REJECTED
    if score >= 9000 and support_coverage_bp == 10000 and not open_conflict and promotion_valid:
        return Disposition.ACCEPTED
    return Disposition.REVIEW_REQUIRED


__all__ = [
    "CalibrationState",
    "Confidence",
    "Disposition",
    "decide",
]
