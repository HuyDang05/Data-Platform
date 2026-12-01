from data_platform.layer2_processing.m05_entity_resolution.domain import (
    Thresholds,
    assess,
    classify,
    decide,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import DecisionZone


def test_conflict_precedence_and_threshold_boundaries() -> None:
    thresholds = Thresholds(auto_link_enabled=True)
    assert classify(6999, thresholds) == DecisionZone.NO_LINK
    assert classify(7000, thresholds) == DecisionZone.NEEDS_REVIEW
    assert classify(9000, thresholds) == DecisionZone.AUTO_LINK
    fatal = assess(trusted_identifier_conflict=True, trusted_source_conflict=True)
    assert (
        decide("a" * 64, 1, 9999, fatal, thresholds, minimum_evidence=True).zone
        == DecisionZone.NO_LINK
    )
    reviewable = assess(trusted_source_conflict=True)
    assert (
        decide("a" * 64, 1, 9999, reviewable, thresholds, minimum_evidence=True).zone
        == DecisionZone.NEEDS_REVIEW
    )
    assert (
        decide("a" * 64, 1, 9999, (), thresholds, minimum_evidence=False).zone
        == DecisionZone.NEEDS_REVIEW
    )
    inactive = Thresholds()
    assert decide("a" * 64, 1, 9000, (), inactive, minimum_evidence=True).reason_codes == (
        "AUTO_LINK_NOT_PROMOTED",
    )
