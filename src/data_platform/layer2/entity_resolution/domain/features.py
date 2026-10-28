"""Fixed-denominator feature aggregation without missing-value renormalization."""

from dataclasses import dataclass

from data_platform.layer2.entity_resolution.public.v1 import FeatureAvailability

from .canonicalization import digest, round_half_even


@dataclass(frozen=True, slots=True)
class Feature:
    code: str
    availability: FeatureAvailability
    value_bp: int | None
    weight_bp: int
    evidence_root: str

    @property
    def contribution(self) -> int:
        if self.availability != FeatureAvailability.OBSERVED or self.value_bp is None:
            return 0
        return self.value_bp * self.weight_bp


def aggregate(features: tuple[Feature, ...], *, denominator: int = 10_000) -> tuple[int, str]:
    score = max(
        0, min(10_000, round_half_even(sum(item.contribution for item in features), denominator))
    )
    return score, digest("feature-vector", features)


__all__ = ["Feature", "aggregate"]
