from datetime import UTC, datetime, timedelta

from data_platform.layer2.entity_resolution.domain import Feature, aggregate
from data_platform.layer2.entity_resolution.infrastructure.matching import (
    edit_similarity,
    temporal_bucket,
    token_overlap,
)
from data_platform.layer2.entity_resolution.public.v1 import FeatureAvailability


def test_fixed_denominator_missingness_and_similarity_vectors() -> None:
    features = (
        Feature("EMAIL", FeatureAvailability.OBSERVED, 10_000, 6_000, "a" * 64),
        Feature("NAME", FeatureAvailability.MISSING, None, 4_000, "b" * 64),
    )
    score, checksum = aggregate(features)
    assert score == 6000 and len(checksum) == 64
    assert token_overlap("Alice Nguyen", "Nguyen Alice") == 10_000
    assert edit_similarity("customer", "customer") == 10_000
    now = datetime.now(UTC)
    assert temporal_bucket(now, now + timedelta(days=5)) == ("WITHIN_MONTH", 7500)
    assert temporal_bucket(None, now) == ("MISSING", 0)
