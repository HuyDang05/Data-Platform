from data_platform.layer2_processing.m05_entity_resolution.application.commands import (
    GenerateCandidates,
    ScoreCandidate,
)
from data_platform.layer2_processing.m05_entity_resolution.domain import (
    BlockHit,
    Feature,
    Thresholds,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    DecisionZone,
    FeatureAvailability,
)


def test_customer_resolution_is_deterministic_without_llm() -> None:
    candidate = GenerateCandidates()(
        [BlockHit("customer-db", "customer-doc", "EMAIL", 10, "a" * 64)], 10
    )[0]
    features = (Feature("EMAIL", FeatureAvailability.OBSERVED, 10_000, 10_000, "b" * 64),)
    decision = ScoreCandidate()(
        candidate.candidate_id,
        1,
        features,
        (),
        Thresholds(auto_link_enabled=True),
        minimum_evidence=True,
    )
    assert decision.zone == DecisionZone.AUTO_LINK
    assert decision == ScoreCandidate()(
        candidate.candidate_id,
        1,
        features,
        (),
        Thresholds(auto_link_enabled=True),
        minimum_evidence=True,
    )
