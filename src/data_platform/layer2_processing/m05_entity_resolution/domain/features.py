"""Fixed-denominator feature aggregation without missing-value renormalization."""

from dataclasses import dataclass

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import FeatureAvailability

from .canonicalization import digest, round_half_even


def token_overlap(left: str, right: str, *, max_tokens: int = 128) -> int:
    a = set(left.casefold().split()[:max_tokens])
    b = set(right.casefold().split()[:max_tokens])
    return 0 if not a and not b else len(a & b) * 10_000 // len(a | b)


def edit_similarity(left: str, right: str, *, max_chars: int = 512) -> int:
    a, b = left.casefold()[:max_chars], right.casefold()[:max_chars]
    if a == b:
        return 10_000
    previous = list(range(len(b) + 1))
    for index, char in enumerate(a, 1):
        current = [index]
        for column, other in enumerate(b, 1):
            current.append(
                min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (char != other))
            )
        previous = current
    maximum = max(len(a), len(b), 1)
    return (maximum - previous[-1]) * 10_000 // maximum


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


__all__ = ["Feature", "aggregate", "edit_similarity", "token_overlap"]
