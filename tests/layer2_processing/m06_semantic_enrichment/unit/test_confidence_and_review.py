from data_platform.layer2_processing.m06_semantic_enrichment.domain.confidence import (
    CalibrationState,
    Confidence,
    Disposition,
    decide,
)


def test_t06_09_8400_requires_review() -> None:
    confidence = Confidence(
        processor_bp=8400,
        evidence_bp=8400,
        source_bp=8400,
        consistency_bp=8400,
        calibration=CalibrationState.CALIBRATED,
    )
    assert confidence.raw_score_bp == 8400
    assert (
        decide(confidence, support_coverage_bp=10000, promotion_valid=True)
        == Disposition.REVIEW_REQUIRED
    )


def test_t06_09_uncalibrated_9800_is_capped() -> None:
    confidence = Confidence(
        processor_bp=9800,
        evidence_bp=9800,
        source_bp=9800,
        consistency_bp=9800,
        calibration=CalibrationState.UNCALIBRATED,
    )
    assert confidence.raw_score_bp == 9800
    assert confidence.decision_score_bp == 8999
    assert (
        decide(confidence, support_coverage_bp=10000, promotion_valid=True)
        == Disposition.REVIEW_REQUIRED
    )
